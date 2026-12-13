// SPDX-License-Identifier: BSD-2-Clause
// Native microphone helper. Keep Apple's voice processor outside Unreal:
// its C++ allocations are incompatible with Unreal's global delete overrides.
#import <AVFoundation/AVFoundation.h>
#import <CoreAudio/CoreAudio.h>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <unistd.h>

static bool WriteAll(const void* data, size_t bytes)
{
    const char* next = static_cast<const char*>(data);
    while (bytes > 0) {
        ssize_t written = write(STDOUT_FILENO, next, bytes);
        if (written < 0 && errno == EINTR) continue;
        if (written <= 0) return false;
        next += written;
        bytes -= written;
    }
    return true;
}

int main(int argc, const char* argv[])
{
    @autoreleasepool {
        AudioDeviceID device = kAudioObjectUnknown;
        double rate = 16000;
        double measureSeconds = 0;
        bool bypass = false;
        for (int i = 1; i < argc; ++i) {
            if (!strcmp(argv[i], "--device") && i + 1 < argc) device = strtoul(argv[++i], nullptr, 10);
            else if (!strcmp(argv[i], "--rate") && i + 1 < argc) rate = strtod(argv[++i], nullptr);
            else if (!strcmp(argv[i], "--measure") && i + 1 < argc) measureSeconds = strtod(argv[++i], nullptr);
            else if (!strcmp(argv[i], "--bypass")) bypass = true;
            else { fprintf(stderr, "Unknown microphone argument\n"); return 2; }
        }
        if (rate != 16000 || (bypass && measureSeconds <= 0)) return 2;
        AVAudioEngine* engine = [[AVAudioEngine alloc] init];
        AVAudioInputNode* input = engine.inputNode;
        NSError* error = nil;
        if (device != kAudioObjectUnknown && ![input.AUAudioUnit setDeviceID:device error:&error]) {
            fprintf(stderr, "Cannot select microphone: %s\n", error.localizedDescription.UTF8String);
            return 1;
        }
        if (![input setVoiceProcessingEnabled:YES error:&error]) {
            fprintf(stderr, "Cannot enable echo cancellation: %s\n", error.localizedDescription.UTF8String);
            return 1;
        }
        input.voiceProcessingBypassed = bypass;
        // The game already adapts its speech threshold to room noise. Keep
        // gain stable so residual echo is not amplified during quiet periods.
        input.voiceProcessingAGCEnabled = NO;
        AVAudioVoiceProcessingOtherAudioDuckingConfiguration ducking = {};
        ducking.enableAdvancedDucking = NO;
        ducking.duckingLevel = AVAudioVoiceProcessingOtherAudioDuckingLevelMin;
        input.voiceProcessingOtherAudioDuckingConfiguration = ducking;

        fprintf(stderr, "Microphone authorization status: %ld\n", (long)[AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeAudio]);
        AVAudioFormat* hardwareFormat = [input outputFormatForBus:0];
        // VoiceProcessingIO exposes extra reference channels in its aggregate
        // format. Capture the processed microphone channel, not their downmix.
        AVAudioFormat* format = [[AVAudioFormat alloc] initStandardFormatWithSampleRate:hardwareFormat.sampleRate channels:1];
        if (format.sampleRate <= 0 || format.channelCount == 0) return 1;
        [engine connect:input to:engine.mainMixerNode format:format];
        [engine connect:engine.mainMixerNode to:engine.outputNode format:format];
        engine.mainMixerNode.outputVolume = 0;
        AVAudioFormat* pcm = [[AVAudioFormat alloc] initWithCommonFormat:AVAudioPCMFormatInt16
            sampleRate:rate channels:1 interleaved:NO];
        AVAudioConverter* converter = [[AVAudioConverter alloc] initFromFormat:format toFormat:pcm];
        if (!converter) return 1;
        // Captured by pointer: these live until stop/removeTap finishes below.
        std::atomic<bool> ready{false}, failed{false};
        std::atomic<uint64_t> samples{0};
        std::atomic<double> energy{0};
        auto* readyPtr = &ready;
        auto* failedPtr = &failed;
        auto* samplesPtr = &samples;
        auto* energyPtr = &energy;
        [input installTapOnBus:0 bufferSize:480 format:format block:^(AVAudioPCMBuffer* buffer, AVAudioTime*) {
            if (!readyPtr->load()) return;
            @autoreleasepool {
                AVAudioFrameCount capacity = static_cast<AVAudioFrameCount>(ceil(buffer.frameLength * rate / format.sampleRate)) + 64;
                AVAudioPCMBuffer* output = [[AVAudioPCMBuffer alloc] initWithPCMFormat:pcm frameCapacity:capacity];
                __block bool supplied = false;
                NSError* conversionError = nil;
                AVAudioConverterOutputStatus status = [converter convertToBuffer:output error:&conversionError
                    withInputFromBlock:^AVAudioBuffer*(AVAudioPacketCount, AVAudioConverterInputStatus* inputStatus) {
                        if (supplied) { *inputStatus = AVAudioConverterInputStatus_NoDataNow; return nil; }
                        supplied = true;
                        *inputStatus = AVAudioConverterInputStatus_HaveData;
                        return buffer;
                    }];
                if (status == AVAudioConverterOutputStatus_Error) { failedPtr->store(true); return; }
                const int16_t* frames = output.int16ChannelData[0];
                if (measureSeconds > 0) {
                    double sum = 0;
                    for (unsigned i = 0; i < output.frameLength; ++i) {
                        double sample = frames[i] / 32768.0;
                        sum += sample * sample;
                    }
                    energyPtr->store(energyPtr->load() + sum);
                }
                samplesPtr->fetch_add(output.frameLength);
                if (!WriteAll(frames, output.frameLength * sizeof(int16_t))) failedPtr->store(true);
            }
        }];
        [engine prepare];
        if (![engine startAndReturnError:&error] || !input.voiceProcessingEnabled || (input.voiceProcessingBypassed && !bypass)) {
            fprintf(stderr, "Cannot start processed microphone: %s\n", error.localizedDescription.UTF8String ?: "inactive voice processing");
            [input removeTapOnBus:0];
            return 1;
        }
        fprintf(stderr, "Apple voice processing: enabled=%d bypass=%d, input %.0f Hz/%u channels, output %.0f Hz/mono PCM16\n",
            input.voiceProcessingEnabled, input.voiceProcessingBypassed, format.sampleRate, format.channelCount, rate);
        // A success handshake precedes every PCM byte. Never silently stream raw audio.
        if (!WriteAll("PCMA", 4)) return 1;
        ready.store(true);
        NSDate* deadline = measureSeconds > 0 ? [NSDate dateWithTimeIntervalSinceNow:measureSeconds] : nil;
        const pid_t parent = getppid();
        while (!failed.load() && getppid() == parent && (!deadline || deadline.timeIntervalSinceNow > 0)) {
            [[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.05]];
        }
        ready.store(false);
        [engine stop];
        [input removeTapOnBus:0];
        if (measureSeconds > 0) {
            fprintf(stderr, "Measurement: %llu samples, %.2f dBFS RMS, bypass=%d\n",
                (unsigned long long)samples.load(), 10 * log10(fmax(energy.load() / fmax(samples.load(), 1), 1e-12)), bypass);
        }
        return failed.load() ? 1 : 0;
    }
}
