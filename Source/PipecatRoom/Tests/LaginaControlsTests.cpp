// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaCommands.h"
#include "../LaginaSanctuary.h"
#include "Misc/AutomationTest.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "InputKeyEventArgs.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaCommandTest,"Lagina.Controls.VoiceParsing",
    (EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext) | EAutomationTestFlags::EngineFilter)
bool FLaginaCommandTest::RunTest(const FString&)
{
    struct FCase {const TCHAR* Phrase;ELaginaCommand Action;};
    const FCase Cases[]={
        {TEXT("First-person view."),ELaginaCommand::FirstPerson},
        {TEXT("Could you please switch to third person?"),ELaginaCommand::ThirdPerson},
        {TEXT("Switch camera!"),ELaginaCommand::SwitchView},
        {TEXT("Please move forward."),ELaginaCommand::Forward},
        {TEXT("Walk backwards, please."),ELaginaCommand::Backward},
        {TEXT("Step left"),ELaginaCommand::Left},
        {TEXT("Move right"),ELaginaCommand::Right},
        {TEXT("Turn left."),ELaginaCommand::TurnLeft},
        {TEXT("Turn right"),ELaginaCommand::TurnRight},
        {TEXT("Turn around"),ELaginaCommand::TurnAround},
        {TEXT("Look up"),ELaginaCommand::LookUp},
        {TEXT("Look down"),ELaginaCommand::LookDown},
        {TEXT("Look straight ahead"),ELaginaCommand::LookAhead},
        {TEXT("Stop moving!"),ELaginaCommand::Stop},
        {TEXT("Fermati!"),ELaginaCommand::Stop},
        {TEXT("Arrête !"),ELaginaCommand::Stop},
        {TEXT("Остановись!"),ELaginaCommand::Stop},
        {TEXT("توقف"),ELaginaCommand::Stop},
        {TEXT("停下。"),ELaginaCommand::Stop},
        {TEXT("止まって！"),ELaginaCommand::Stop},
        {TEXT("멈춰"),ELaginaCommand::Stop},
        {TEXT("रुको"),ELaginaCommand::Stop},
        {TEXT("dừng lại"),ELaginaCommand::Stop},
        {TEXT("..."),ELaginaCommand::None},
        {TEXT("Can you stop, please?"),ELaginaCommand::Stop},
        {TEXT("Show the map"),ELaginaCommand::Map},
        {TEXT("Back to my avatar"),ELaginaCommand::ReturnToAvatar},
        {TEXT("Don't move forward"),ELaginaCommand::None},
        {TEXT("Don’t turn left"),ELaginaCommand::None},
        {TEXT("Do not switch camera"),ELaginaCommand::None},
        {TEXT("I think we should move forward with the project"),ELaginaCommand::None},
        {TEXT("The first person I met"),ELaginaCommand::None},
        {TEXT("I saw a bus stop"),ELaginaCommand::None},
        {TEXT("Take me to the temple"),ELaginaCommand::None},
        {TEXT(""),ELaginaCommand::None},
    };
    for(const auto& C:Cases)
        TestEqual(C.Phrase,static_cast<uint8>(LaginaCommands::Parse(C.Phrase)),static_cast<uint8>(C.Action));
    return true;
}

// Runs against the actual Lagina game world, with its capsule collision and template pawn.
// Use -Lagina -LaginaNoVoice -ExecCmds="Automation RunTests Lagina.Controls"
// -TestExit="Automation Test Queue Empty". This test moves its disposable game instance.
class FLaginaControlsLatent final : public IAutomationLatentCommand
{
public:
    explicit FLaginaControlsLatent(FAutomationTestBase* InTest):Test(InTest){}
    bool Update() override
    {
        UWorld* World=nullptr;
        for(const FWorldContext& Context:GEngine->GetWorldContexts())
            if(Context.WorldType==EWorldType::Game || Context.WorldType==EWorldType::PIE) {World=Context.World();break;}
        if(!World || World->GetTimeSeconds()<10)
        {
            if(FPlatformTime::Seconds()-Start>60) {Test->AddError(TEXT("Lagina game world did not become ready"));return true;}
            return false;
        }
        TActorIterator<ALaginaSanctuary> It(World);
        auto* S=It?*It:nullptr;
        auto* P=UGameplayStatics::GetPlayerCharacter(World,0);
        auto* PC=UGameplayStatics::GetPlayerController(World,0);
        if(!S || !P || !PC) {Test->AddError(TEXT("Missing sanctuary/player/controller"));return true;}
        const double Now=World->GetTimeSeconds();
        if(Now<Next) return false;
        switch(Step++)
        {
            case 0:
                Test->TestTrue(TEXT("First person is the starting view"),S->IsFirstPerson());
                Test->TestFalse(TEXT("Interface stays hidden"),S->bShowMap);
                // The entrance now has a wall behind the spawn, which correctly
                // shortens the spring arm. Test its full length in open ground,
                // with a known gaze and no desktop mouse-look interference.
                PC->SetIgnoreLookInput(true);
                P->SetActorLocation(FVector(4500,2000,150),false,nullptr,ETeleportType::TeleportPhysics);
                PC->SetControlRotation(FRotator(0,-90,0));
                S->Command(TEXT("Third person"));Next=Now+.5;break;
            case 1:
                Test->TestFalse(TEXT("Third-person command applied"),S->IsFirstPerson());
                Test->TestFalse(TEXT("Avatar visible in third person"),P->GetMesh()->bOwnerNoSee);
                Test->TestTrue(TEXT("Third-person camera behind avatar"),FVector::Dist(PC->PlayerCameraManager->GetCameraLocation(),P->GetActorLocation())>150);
                S->Command(TEXT("First-person view"));Next=Now+.5;break;
            case 2:
            {
                const FVector Eye=PC->PlayerCameraManager->GetCameraLocation();
                const float Feet=P->GetActorLocation().Z-P->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
                Test->TestTrue(TEXT("First-person eye height is 170 cm"),FMath::IsNearlyEqual(Eye.Z-Feet,170.f,3.f));
                Test->TestTrue(TEXT("First-person camera inside capsule footprint"),FVector::Dist2D(Eye,P->GetActorLocation())<5);
                Test->TestTrue(TEXT("Avatar cannot obscure its own eye camera"),P->GetMesh()->bOwnerNoSee);
                S->Command(TEXT("switch view"));Test->TestFalse(TEXT("Toggle to third person"),S->IsFirstPerson());
                S->Command(TEXT("switch view"));Test->TestTrue(TEXT("Toggle back to first person"),S->IsFirstPerson());
                Before=P->GetActorLocation();S->OnTranscript(TEXT("Move backward"),false);
                Test->TestFalse(TEXT("Interim movement transcript cannot start walking"),S->IsVoiceWalking());
                S->OnTranscript(TEXT("Move backward."),true);Next=Now+.65;break;
            }
            case 3:
                Test->TestTrue(TEXT("Final voice transcript moves the avatar"),FVector::Dist2D(Before,P->GetActorLocation())>40);
                S->OnTranscript(TEXT("Stop!"),false);
                Test->TestFalse(TEXT("Interim stop halts movement immediately"),S->IsVoiceWalking());
                Before=P->GetActorLocation();Next=Now+.3;break;
            case 4:
                Test->TestTrue(TEXT("No drift after stop"),FVector::Dist2D(Before,P->GetActorLocation())<5);
                Yaw=PC->GetControlRotation().Yaw;S->Command(TEXT("turn left"));Next=Now+.85;break;
            case 5:
                Test->TestTrue(TEXT("Turn left rotates 90 degrees"),FMath::Abs(FMath::FindDeltaAngleDegrees(Yaw-90,PC->GetControlRotation().Yaw))<2);
                S->Command(TEXT("look up"));Next=Now+.35;break;
            case 6:
                Test->TestTrue(TEXT("Look up raises gaze"),FMath::IsNearlyEqual(FRotator::NormalizeAxis(PC->GetControlRotation().Pitch),20.f,2.f));
                S->Command(TEXT("show map"));Next=Now+.6;break;
            case 7:
                Test->TestTrue(TEXT("Map opens"),S->bOverview);
                Test->TestFalse(TEXT("Map restores avatar visibility"),P->GetMesh()->bOwnerNoSee);
                S->Command(TEXT("first person"));Next=Now+.5;break;
            case 8:
                Test->TestFalse(TEXT("First-person command exits map"),S->bOverview);
                Test->TestTrue(TEXT("Eye camera restored after map"),FVector::Dist2D(PC->PlayerCameraManager->GetCameraLocation(),P->GetActorLocation())<5);
                S->ShowDetail(1);S->Command(TEXT("third person"));Next=Now+.5;break;
            case 9:
                Test->TestTrue(TEXT("Third-person command exits detail camera"),PC->GetViewTarget()==P);
                S->Command(TEXT("Take me to the altar"));Test->TestTrue(TEXT("Existing destination navigation still starts"),S->bWalking);
                S->SetFirstPerson(true);Test->TestTrue(TEXT("Switching perspective preserves a route"),S->bWalking);
                S->StopWalking();
                // Walk into the actual cella wall. Collision must block and stop voice walking.
                P->SetActorLocation(FVector(-200,200,250),false,nullptr,ETeleportType::TeleportPhysics);
                PC->SetControlRotation(FRotator(0,90,0));S->Command(TEXT("move forward"));Next=Now+3;break;
            case 10:
                Test->TestTrue(TEXT("Cella wall blocks movement"),P->GetActorLocation().Y<365);
                Test->TestFalse(TEXT("Voice walking stops at an obstacle"),S->IsVoiceWalking());
                S->Command(TEXT("move backward"));S->OnVoiceError(TEXT("test disconnect"));
                Test->TestFalse(TEXT("Lost speech connection stops free walking"),S->IsVoiceWalking());
                PC->SetIgnoreLookInput(false);
                return true;
        }
        return false;
    }
private:
    FAutomationTestBase* Test;
    int Step=0;
    double Start=FPlatformTime::Seconds(),Next=0;
    FVector Before=FVector::ZeroVector;
    float Yaw=0;
};

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaControlsTest,"Lagina.Controls.CameraAndMovement",
    (EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext) | EAutomationTestFlags::EngineFilter)
bool FLaginaControlsTest::RunTest(const FString&)
{
    FAutomationTestFramework::Get().EnqueueLatentCommand(MakeShared<FLaginaControlsLatent>(this));
    return true;
}

// Exercise the real input bindings, including repeated Esc, and verify that
// look input cannot rotate the camera until a click resumes capture.
class FLaginaPointerLatent final : public IAutomationLatentCommand
{
public:
    explicit FLaginaPointerLatent(FAutomationTestBase* InTest):Test(InTest){}
    bool Update() override
    {
        UWorld* World=nullptr;
        for(const FWorldContext& C:GEngine->GetWorldContexts())
            if(C.WorldType==EWorldType::Game || C.WorldType==EWorldType::PIE) {World=C.World();break;}
        if(!World || World->GetTimeSeconds()<10)
        {
            if(FPlatformTime::Seconds()-Start>60) {Test->AddError(TEXT("No ready Lagina world"));return true;}
            return false;
        }
        TActorIterator<ALaginaSanctuary> It(World);
        auto* PC=UGameplayStatics::GetPlayerController(World,0);
        auto* Viewport=World->GetGameViewport();
        if(!It || !PC || !Viewport) {Test->AddError(TEXT("Missing pointer-test world/controller/viewport"));return true;}
        if(World->GetTimeSeconds()<Next) return false;
        auto Tap=[&](FKey Key)
        {
            for(EInputEvent Event:{IE_Pressed,IE_Released})
                PC->InputKey(FInputKeyEventArgs(Viewport->Viewport,INPUTDEVICEID_NONE,Key,Event,FPlatformTime::Cycles64()));
        };
        switch(Step++)
        {
            case 0:
                Before=PC->GetControlRotation();
                Tap(EKeys::Escape);break;
            case 1:
                Test->TestTrue(TEXT("Esc releases the pointer through its input binding"),It->IsPointerReleased());
                Test->TestTrue(TEXT("Released cursor is visible"),PC->bShowMouseCursor);
                Test->TestTrue(TEXT("Pointer can leave the window"),Viewport->GetMouseLockMode()==EMouseLockMode::DoNotLock);
                Test->TestTrue(TEXT("Viewport still accepts the resume click"),!Viewport->IgnoreInput());
                Before=PC->GetControlRotation();PC->AddYawInput(20);PC->AddPitchInput(15);
                Tap(EKeys::Escape);break;
            case 2:
                Test->TestTrue(TEXT("Released mouse-look cannot rotate the view"),PC->GetControlRotation().Equals(Before,.01));
                Test->TestTrue(TEXT("A second Esc keeps the pointer released"),It->IsPointerReleased());
                Tap(EKeys::LeftMouseButton);break;
            case 3:
                Test->TestFalse(TEXT("Click resumes capture through its input binding"),It->IsPointerReleased());
                Test->TestFalse(TEXT("Captured pointer is hidden"),PC->bShowMouseCursor);
                Test->TestFalse(TEXT("Repeated Esc did not leave look input stuck"),PC->IsLookInputIgnored());
                Test->TestTrue(TEXT("Capture persists after the click is released"),Viewport->GetMouseCaptureMode()==EMouseCaptureMode::CapturePermanently);
                Before=PC->GetControlRotation();PC->AddYawInput(20);break;
            case 4:
                Test->TestTrue(TEXT("Mouse-look rotates again after recapture"),FMath::Abs(FMath::FindDeltaAngleDegrees(Before.Yaw,PC->GetControlRotation().Yaw))>1);
                PC->SetControlRotation(Before);
                return true;
        }
        Next=World->GetTimeSeconds()+.15;
        return false;
    }
private:
    FAutomationTestBase* Test;
    int32 Step=0;
    double Start=FPlatformTime::Seconds(),Next=0;
    FRotator Before=FRotator::ZeroRotator;
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaPointerTest,"Lagina.Controls.MouseRelease",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaPointerTest::RunTest(const FString&)
{
    FAutomationTestFramework::Get().EnqueueLatentCommand(MakeShared<FLaginaPointerLatent>(this));
    return true;
}
#endif
