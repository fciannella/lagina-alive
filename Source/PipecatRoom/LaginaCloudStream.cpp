#include "LaginaCloudStream.h"

#if PLATFORM_LINUX

#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"
#include "Misc/CommandLine.h"
#include "Misc/CoreDelegates.h"
#include "Misc/Parse.h"
#include "Rendering/SlateRenderer.h"
#include "RenderingThread.h"
#include "RHICommandList.h"
#include "RHIGPUReadback.h"
#include "Slate/SlateViewportProvider.h"

THIRD_PARTY_INCLUDES_START
#include <fcntl.h>
#include <sys/file.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>
THIRD_PARTY_INCLUDES_END

namespace
{
constexpr char FramePath[] = "/tmp/lagina-cloud/frame.bgra";
constexpr char InputPath[] = "/tmp/lagina-cloud/input.sock";

struct FFrameHeader
{
	uint32 Width;
	uint32 Height;
	uint64 Sequence;
};
static_assert(sizeof(FFrameHeader) == 16);

enum class EInputKind : int32 { Key, MouseButton, MouseDelta, Reset };

struct FInputPacket
{
	EInputKind Kind;
	int32 First;
	int32 Second;
};
static_assert(sizeof(FInputPacket) == 12);

FKey TranslateKey(int32 Code)
{
	static const FKey Digits[] = {
		EKeys::Zero, EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four,
		EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine
	};
	if (Code >= '0' && Code <= '9')
	{
		return Digits[Code - '0'];
	}
	if (Code >= 'A' && Code <= 'Z')
	{
		TCHAR Name[] = { static_cast<TCHAR>(Code), 0 };
		return FKey(FName(Name));
	}
	switch (Code)
	{
		case 0x08: return EKeys::BackSpace;
		case 0x10: case 0xA0: return EKeys::LeftShift;
		case 0xA1: return EKeys::RightShift;
		case 0x1B: return EKeys::Escape;
		case 0x20: return EKeys::SpaceBar;
		// StreamSDK uses extended key codes for browser cursor keys.
		case 0x25: case 0x202: return EKeys::Left;
		case 0x26: case 0x203: return EKeys::Up;
		case 0x27: case 0x204: return EKeys::Right;
		case 0x28: case 0x205: return EKeys::Down;
		default: return EKeys::Invalid;
	}
}

FKey TranslateMouseButton(int32 Button)
{
	switch (Button)
	{
		case 1: return EKeys::LeftMouseButton;
		case 2: return EKeys::MiddleMouseButton;
		case 3: return EKeys::RightMouseButton;
		default: return EKeys::Invalid;
	}
}

class FLaginaCloudStream
{
public:
	bool Start()
	{
		FrameFile = open(FramePath, O_RDWR | O_CLOEXEC);
		struct stat FileInfo = {};
		if (FrameFile < 0 || fstat(FrameFile, &FileInfo) != 0 || FileInfo.st_size <= sizeof(FFrameHeader))
		{
			return false;
		}
		FrameCapacity = FileInfo.st_size;
		void* Mapping = mmap(nullptr, FrameCapacity, PROT_READ | PROT_WRITE, MAP_SHARED, FrameFile, 0);
		if (Mapping == MAP_FAILED)
		{
			return false;
		}
		Frame = static_cast<FFrameHeader*>(Mapping);
		InputSocket = socket(AF_UNIX, SOCK_DGRAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
		sockaddr_un Address = {};
		Address.sun_family = AF_UNIX;
		FMemory::Memcpy(Address.sun_path, InputPath, sizeof(InputPath));
		if (InputSocket < 0 || bind(InputSocket, reinterpret_cast<sockaddr*>(&Address), sizeof(Address)) != 0)
		{
			return false;
		}
		bOwnsInputPath = true;
		BeginFrameHandle = FCoreDelegates::OnBeginFrame.AddRaw(this, &FLaginaCloudStream::BeginFrame);
		return true;
	}

	~FLaginaCloudStream()
	{
		FCoreDelegates::OnBeginFrame.Remove(BeginFrameHandle);
		if (CaptureHandle.IsValid() && FSlateApplication::IsInitialized())
		{
			FSlateApplication::Get().GetRenderer()->OnBackBufferReadyToPresent().Remove(CaptureHandle);
			FlushRenderingCommands();
		}
		Readback.Reset();
		if (bOwnsInputPath)
		{
			unlink(InputPath);
		}
		if (InputSocket >= 0)
		{
			close(InputSocket);
		}
		if (Frame)
		{
			munmap(Frame, FrameCapacity);
		}
		if (FrameFile >= 0)
		{
			close(FrameFile);
		}
	}

private:
	void BeginFrame()
	{
		if (!CaptureHandle.IsValid() && FSlateApplication::IsInitialized())
		{
			if (FSlateRenderer* Renderer = FSlateApplication::Get().GetRenderer())
			{
				CaptureHandle = Renderer->OnBackBufferReadyToPresent().AddRaw(this, &FLaginaCloudStream::Capture);
			}
		}
		UWorld* World = GEngine && GEngine->GameViewport ? GEngine->GameViewport->GetWorld() : nullptr;
		APlayerController* Controller = World ? World->GetFirstPlayerController() : nullptr;
		if (!Controller || !Controller->PlayerInput)
		{
			return;
		}

		FIntPoint MouseDelta(0, 0);
		FInputPacket Packet;
		for (int32 Index = 0; Index < 512; ++Index)
		{
			const ssize_t Count = recv(InputSocket, &Packet, sizeof(Packet), MSG_TRUNC);
			if (Count < 0)
			{
				break;
			}
			if (Count != sizeof(Packet))
			{
				continue;
			}
			if (Packet.Kind == EInputKind::MouseDelta)
			{
				MouseDelta += FIntPoint(FMath::Clamp(Packet.First, -256, 256), FMath::Clamp(Packet.Second, -256, 256));
			}
			else if (Packet.Kind == EInputKind::Reset)
			{
				for (const FKey& Key : PressedKeys)
				{
					Controller->InputKey(FInputKeyEventArgs::CreateSimulated(Key, IE_Released, 0.0f));
				}
				PressedKeys.Reset();
				MouseDelta = FIntPoint(0, 0);
			}
			else if (Packet.Kind == EInputKind::Key || Packet.Kind == EInputKind::MouseButton)
			{
				const FKey Key = Packet.Kind == EInputKind::Key ? TranslateKey(Packet.First) : TranslateMouseButton(Packet.First);
				const bool bDown = Packet.Second != 0;
				if (Key.IsValid() && PressedKeys.Contains(Key) != bDown)
				{
					Controller->InputKey(FInputKeyEventArgs::CreateSimulated(Key, bDown ? IE_Pressed : IE_Released, bDown ? 1.0f : 0.0f));
					if (bDown)
					{
						PressedKeys.Add(Key);
					}
					else
					{
						PressedKeys.Remove(Key);
					}
				}
			}
		}
		if (MouseDelta != FIntPoint::ZeroValue)
		{
			Controller->InputKey(FInputKeyEventArgs::CreateSimulated(EKeys::MouseX, IE_Axis, MouseDelta.X, 1));
			Controller->InputKey(FInputKeyEventArgs::CreateSimulated(EKeys::MouseY, IE_Axis, -MouseDelta.Y, 1));
		}
	}

	void Capture(SWindow&, ISlateViewportProvider& Viewport)
	{
		if (!Readback)
		{
			Readback = MakeUnique<FRHIGPUTextureReadback>(TEXT("LaginaCloudStream"));
		}
		const double Now = FPlatformTime::Seconds();
		if (bCopyPending)
		{
			if (!Readback->IsReady())
			{
				return;
			}
			if (flock(FrameFile, LOCK_EX | LOCK_NB) == 0)
			{
				int32 RowPitch = 0;
				const uint8* Pixels = static_cast<const uint8*>(Readback->Lock(RowPitch));
				if (Pixels)
				{
					uint8* Output = reinterpret_cast<uint8*>(Frame + 1);
					const uint32 RowBytes = CopySize.X * 4;
					for (int32 Row = 0; Row < CopySize.Y; ++Row)
					{
						FMemory::Memcpy(Output + Row * RowBytes, Pixels + Row * RowPitch * 4, RowBytes);
					}
					Frame->Width = CopySize.X;
					Frame->Height = CopySize.Y;
					++Frame->Sequence;
					Readback->Unlock();
				}
				flock(FrameFile, LOCK_UN);
			}
			bCopyPending = false;
		}

		FRHITexture* Texture = Viewport.GetBackBufferResource();
		if (!Texture || Now < NextCapture)
		{
			return;
		}
		const FIntPoint Size = Texture->GetDesc().Extent;
		const EPixelFormat Format = Texture->GetFormat();
		if (Format != PF_B8G8R8A8 || sizeof(FFrameHeader) + uint64(Size.X) * Size.Y * 4 > FrameCapacity)
		{
			if (!bLoggedFormat)
			{
				UE_LOG(LogTemp, Error, TEXT("Lagina cloud stream requires a BGRA8 back buffer that fits the shared frame. Got %s (%dx%d)."),
					*FString(GPixelFormats[Format].Name), Size.X, Size.Y);
				bLoggedFormat = true;
			}
			return;
		}
		FRHICommandListImmediate& Commands = FRHICommandListExecutor::GetImmediateCommandList();
		Commands.Transition(FRHITransitionInfo(Texture, ERHIAccess::Unknown, ERHIAccess::CopySrc));
		Readback->EnqueueCopy(Commands, Texture);
		CopySize = Size;
		bCopyPending = true;
		NextCapture = Now + 1.0 / 30.0;
	}

	FDelegateHandle BeginFrameHandle;
	FDelegateHandle CaptureHandle;
	TUniquePtr<FRHIGPUTextureReadback> Readback;
	TSet<FKey> PressedKeys;
	FFrameHeader* Frame = nullptr;
	uint64 FrameCapacity = 0;
	int FrameFile = -1;
	int InputSocket = -1;
	FIntPoint CopySize;
	double NextCapture = 0.0;
	bool bCopyPending = false;
	bool bLoggedFormat = false;
	bool bOwnsInputPath = false;
};

TUniquePtr<FLaginaCloudStream> CloudStream;
FDelegateHandle PreExitHandle;
}

void StartLaginaCloudStream()
{
	if (FParse::Param(FCommandLine::Get(), TEXT("LaginaCloudStream")))
	{
		CloudStream = MakeUnique<FLaginaCloudStream>();
		if (!CloudStream->Start())
		{
			UE_LOG(LogTemp, Fatal, TEXT("Could not open the Lagina cloud frame and input bridge."));
		}
		PreExitHandle = FCoreDelegates::OnEnginePreExit.AddStatic(&StopLaginaCloudStream);
	}
}

void StopLaginaCloudStream()
{
	FCoreDelegates::OnEnginePreExit.Remove(PreExitHandle);
	CloudStream.Reset();
}

#endif
