// Copyright (c) 2026
// SPDX-License-Identifier: BSD-2-Clause

#include "../PipecatMicrophone.h"

#if PLATFORM_MAC

#include "HAL/PlatformProcess.h"
#include "Interfaces/IPluginManager.h"
#include "Misc/Paths.h"
#include <thread>
#include "Mac/MacSystemIncludes.h"

#include "Apple/PreAppleSystemHeaders.h"
#import <CoreAudio/CoreAudio.h>
#include <signal.h>
#include <sys/wait.h>
#include "Apple/PostAppleSystemHeaders.h"

DEFINE_LOG_CATEGORY_STATIC(LogPipecatMicrophone, Log, All);

namespace
{
FString DeviceName(AudioDeviceID Device)
{
	AudioObjectPropertyAddress Address = {kAudioObjectPropertyName, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain};
	CFStringRef Name = nullptr;
	UInt32 Size = sizeof(Name);
	if (AudioObjectGetPropertyData(Device, &Address, 0, nullptr, &Size, &Name) != noErr || !Name)
	{
		return TEXT("unknown device");
	}
	const FString Result(UTF8_TO_TCHAR([(__bridge NSString*)Name UTF8String]));
	CFRelease(Name);
	return Result;
}

AudioDeviceID DefaultDevice(AudioObjectPropertySelector Selector)
{
	AudioObjectPropertyAddress Address = {
		Selector, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain};
	AudioDeviceID Default = kAudioObjectUnknown;
	UInt32 Size = sizeof(Default);
	AudioObjectGetPropertyData(kAudioObjectSystemObject, &Address, 0, nullptr, &Size, &Default);
	return Default;
}

AudioDeviceID ChooseDevice(const FString& Wanted)
{
	const AudioDeviceID Default = DefaultDevice(kAudioHardwarePropertyDefaultInputDevice);
	if (Wanted.IsEmpty())
	{
		return Default;
	}

	AudioObjectPropertyAddress Address = {
		kAudioHardwarePropertyDevices, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain};
	UInt32 Size = 0;
	if (AudioObjectGetPropertyDataSize(kAudioObjectSystemObject, &Address, 0, nullptr, &Size) == noErr)
	{
		TArray<AudioDeviceID> Devices;
		Devices.SetNumUninitialized(Size / sizeof(AudioDeviceID));
		if (AudioObjectGetPropertyData(kAudioObjectSystemObject, &Address, 0, nullptr, &Size, Devices.GetData()) == noErr)
		{
			for (AudioDeviceID Device : Devices)
			{
				AudioObjectPropertyAddress Streams = {
					kAudioDevicePropertyStreams, kAudioDevicePropertyScopeInput, kAudioObjectPropertyElementMain};
				UInt32 StreamSize = 0;
				if (AudioObjectGetPropertyDataSize(Device, &Streams, 0, nullptr, &StreamSize) == noErr && StreamSize > 0
					&& DeviceName(Device).Contains(Wanted))
				{
					return Device;
				}
			}
		}
	}
	UE_LOG(LogPipecatMicrophone, Warning, TEXT("No microphone called \"%s\": using the default"), *Wanted);
	return Default;
}

// Apple voice processing runs in a small system-allocated process. Loading it
// directly into UE 5.8 crashes in VoiceProcessor when Apple's allocations reach
// Unreal's overridden operator delete[], even with -ansimalloc.
class FPipecatMicrophoneMac : public IPipecatMicrophoneCapture
{
public:
    explicit FPipecatMicrophoneMac(FOnAudio InOnAudio) : OnAudio(MoveTemp(InOnAudio)) {}

    virtual ~FPipecatMicrophoneMac() override
    {
        Running = false;
        if (Reader.joinable()) Reader.join();
        StopHelper();
    }

    bool Open(int32 InSampleRate, const FString& InWanted)
    {
        const TSharedPtr<IPlugin> Plugin = IPluginManager::Get().FindPlugin(TEXT("Pipecat"));
        if (!Plugin) return false;
        Helper = FPaths::ConvertRelativePathToFull(Plugin->GetBaseDir() / TEXT("Binaries/Mac/PipecatMicrophone"));
        if (!FPaths::FileExists(Helper))
        {
            UE_LOG(LogPipecatMicrophone, Error, TEXT("Missing Mac echo-cancellation helper. Run setup-mac.sh."));
            return false;
        }
        SampleRate = InSampleRate;
        Wanted = InWanted;
        // A temporarily absent device must not disable capture for the session.
        StartHelper();
        Running = true;
        Reader = std::thread([this]() { ReadAudio(); });
        return true;
    }

private:
    bool StartHelper()
    {
        Device = ChooseDevice(Wanted);
        OutputDevice = DefaultDevice(kAudioHardwarePropertyDefaultOutputDevice);
        if (Device == kAudioObjectUnknown || !FPlatformProcess::CreatePipe(ReadPipe, WritePipe)
            || !FPlatformProcess::CreatePipe(ErrorReadPipe, ErrorWritePipe))
        {
            UE_LOG(LogPipecatMicrophone, Warning, TEXT("Unable to prepare Mac microphone capture; will retry"));
            StopHelper();
            return false;
        }
        const FString Args = FString::Printf(TEXT("--device %u --rate %d"), Device, SampleRate);
        Name = DeviceName(Device);
        Process = FPlatformProcess::CreateProc(*Helper, *Args, false, true, true, &ProcessId, 0, nullptr, WritePipe, nullptr, ErrorWritePipe);
        // Only the child owns the write ends now; EOF can be detected on exit.
        FPlatformProcess::ClosePipe(nullptr, WritePipe);
        FPlatformProcess::ClosePipe(nullptr, ErrorWritePipe);
        WritePipe = ErrorWritePipe = nullptr;
        if (!Process.IsValid())
        {
            UE_LOG(LogPipecatMicrophone, Warning, TEXT("Unable to launch Mac echo-cancellation helper; will retry"));
            StopHelper();
            return false;
        }
        UE_LOG(LogPipecatMicrophone, Log, TEXT("Mac microphone helper launched: pid=%u, input=%s, output=%s"),
            ProcessId, *Name, *DeviceName(OutputDevice));
        return true;
    }

    bool IsHelperRunning() const
    {
        // On this macOS version waitid can report CLD_STOPPED even with
        // WEXITED. Unreal 5.8 tests only si_pid and then attempts to reap the
        // still-live child. Check the event type before using its wait API.
        siginfo_t Info = {};
        int Result;
        do
        {
            Result = waitid(P_PID, static_cast<id_t>(ProcessId), &Info, WEXITED | WNOHANG | WNOWAIT);
        }
        while (Result != 0 && errno == EINTR);
        if (Result != 0) return kill(static_cast<pid_t>(ProcessId), 0) == 0 || errno == EPERM;
        return Info.si_pid == 0 || (Info.si_code != CLD_EXITED && Info.si_code != CLD_KILLED && Info.si_code != CLD_DUMPED);
    }

    void StopHelper()
    {
        if (Process.IsValid())
        {
            if (IsHelperRunning())
            {
                FPlatformProcess::TerminateProc(Process);
                const double Deadline = FPlatformTime::Seconds() + 0.5;
                while (IsHelperRunning() && FPlatformTime::Seconds() < Deadline)
                {
                    FPlatformProcess::Sleep(0.01f);
                }
                // SIGTERM alone cannot stop a hung/suspended helper. This PID
                // belongs to our still-unreaped child, never another app.
                if (ProcessId && IsHelperRunning()) kill(static_cast<pid_t>(ProcessId), SIGKILL);
                // Do not pass a stopped-child notification to Unreal's wait.
                while (IsHelperRunning()) FPlatformProcess::Sleep(0.005f);
            }
            FPlatformProcess::WaitForProc(Process);
            FPlatformProcess::CloseProc(Process);
            Process = FProcHandle();
        }
        ProcessId = 0;
        FPlatformProcess::ClosePipe(ReadPipe, WritePipe);
        FPlatformProcess::ClosePipe(ErrorReadPipe, ErrorWritePipe);
        ReadPipe = WritePipe = ErrorReadPipe = ErrorWritePipe = nullptr;
    }

    void ReadAudio()
    {
        TArray<uint8> Bytes, Pending;
        TArray<int16> Frames;
        bool bHeader = false;
        bool bStarted = false;
        double LastAudio = FPlatformTime::Seconds();
        double NextDeviceCheck = LastAudio + 1.0;
        double NextRetry = LastAudio + 1.0;
        double RetryDelay = 1.0;
        while (Running)
        {
            const double Now = FPlatformTime::Seconds();
            if (!Process.IsValid())
            {
                if (Now >= NextRetry)
                {
                    if (StartHelper())
                    {
                        LastAudio = FPlatformTime::Seconds();
                        NextDeviceCheck = LastAudio + 1.0;
                    }
                    else
                    {
                        NextRetry = Now + RetryDelay;
                        RetryDelay = FMath::Min(RetryDelay * 2.0, 5.0);
                    }
                }
                FPlatformProcess::Sleep(0.05f);
                continue;
            }

            const TCHAR* RestartReason = nullptr;
            if (Now >= NextDeviceCheck)
            {
                NextDeviceCheck = Now + 1.0;
                const AudioDeviceID NewInput = DefaultDevice(kAudioHardwarePropertyDefaultInputDevice);
                const AudioDeviceID NewOutput = DefaultDevice(kAudioHardwarePropertyDefaultOutputDevice);
                if (Wanted.IsEmpty() && NewInput != kAudioObjectUnknown && NewInput != Device)
                    RestartReason = TEXT("default microphone changed");
                else if (NewOutput != kAudioObjectUnknown && NewOutput != OutputDevice)
                    RestartReason = TEXT("default audio output changed");
            }
            const FString Error = FPlatformProcess::ReadPipe(ErrorReadPipe).TrimStartAndEnd();
            if (!Error.IsEmpty()) UE_LOG(LogPipecatMicrophone, Log, TEXT("Mac audio: %s"), *Error);
            if (!RestartReason && FPlatformProcess::ReadPipeToArray(ReadPipe, Bytes))
            {
                Pending.Append(Bytes);
                if (!bHeader && Pending.Num() >= 4)
                {
                    if (FMemory::Memcmp(Pending.GetData(), "PCMA", 4) != 0)
                    {
                        RestartReason = TEXT("invalid microphone handshake");
                    }
                    else
                    {
                        Pending.RemoveAt(0, 4, EAllowShrinking::No);
                        bHeader = true;
                    }
                }
                if (bHeader && Pending.Num() >= 2)
                {
                    Frames.SetNumUninitialized(Pending.Num() / 2, EAllowShrinking::No);
                    FMemory::Memcpy(Frames.GetData(), Pending.GetData(), Frames.Num() * sizeof(int16));
                    Pending.RemoveAt(0, Frames.Num() * sizeof(int16), EAllowShrinking::No);
                    if (!bStarted)
                    {
                        UE_LOG(LogPipecatMicrophone, Log, TEXT("Microphone started at %d Hz: %s, with Apple voice-processing echo cancellation"), SampleRate, *Name);
                        bStarted = true;
                        RetryDelay = 1.0;
                    }
                    LastAudio = FPlatformTime::Seconds();
                    OnAudio(Frames.GetData(), Frames.Num());
                }
            }
            else if (!RestartReason && !IsHelperRunning())
            {
                RestartReason = TEXT("microphone helper exited");
            }
            if (!RestartReason && FPlatformTime::Seconds() - LastAudio > 10.0)
            {
                RestartReason = TEXT("microphone stopped delivering audio");
            }
            if (RestartReason)
            {
                UE_LOG(LogPipecatMicrophone, Warning, TEXT("Mac audio reconnecting: %s"), RestartReason);
                StopHelper();
                Pending.Reset();
                bHeader = bStarted = false;
                NextRetry = FPlatformTime::Seconds() + RetryDelay;
                RetryDelay = FMath::Min(RetryDelay * 2.0, 5.0);
            }
            FPlatformProcess::Sleep(0.005f);
        }
    }

    FOnAudio OnAudio;
    FString Helper;
    FString Wanted;
    FString Name;
    int32 SampleRate = 16000;
    AudioDeviceID Device = kAudioObjectUnknown;
    AudioDeviceID OutputDevice = kAudioObjectUnknown;
    uint32 ProcessId = 0;
    FProcHandle Process;
    void* ReadPipe = nullptr;
    void* WritePipe = nullptr;
    void* ErrorReadPipe = nullptr;
    void* ErrorWritePipe = nullptr;
    std::atomic<bool> Running{false};
    std::thread Reader;
};
} // namespace

TUniquePtr<IPipecatMicrophoneCapture> IPipecatMicrophoneCapture::Start(int32 SampleRate, FOnAudio OnAudio, const FString& Device)
{
    TUniquePtr<FPipecatMicrophoneMac> Capture = MakeUnique<FPipecatMicrophoneMac>(MoveTemp(OnAudio));
    if (!Capture->Open(SampleRate, Device)) return nullptr;
    return Capture;
}

#endif // PLATFORM_MAC
