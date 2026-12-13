// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaAvatarCommands.h"
#include "../LaginaSanctuary.h"
#include "../LaginaTour.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputKeyEventArgs.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaAvatarValidationTest,"Lagina.Controls.AvatarValidation",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaAvatarValidationTest::RunTest(const FString&)
{
    FString Text;
    if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectDir()/TEXT("Source/PipecatRoom/Tests/AvatarCommandCases.json"))))
    {AddError(TEXT("Missing shared Python/native command cases"));return false;}
    TArray<TSharedPtr<FJsonValue>> Cases;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Cases))return false;
    for(int32 I=0;I<Cases.Num();++I)
    {
        const auto C=Cases[I]->AsObject();FLaginaAvatarCommand Command;
        const bool Valid=ParseLaginaAvatarCommand(*C->GetObjectField(TEXT("command")),Command);
        TestEqual(*FString::Printf(TEXT("Shared command case %d"),I),Valid,C->GetBoolField(TEXT("valid")));
        if(Valid && Command.Action==TEXT("move"))TestTrue(TEXT("Direction has unit length"),FMath::IsNearlyEqual(Command.Direction.Size(),1.));
    }
    return true;
}

// Exercise validated websocket messages against the real pawn and navigation.
class FLaginaAvatarControls final : public IAutomationLatentCommand
{
public:
    explicit FLaginaAvatarControls(FAutomationTestBase* InTest):Test(InTest){}
    bool Update() override
    {
        UWorld* World=nullptr;
        for(const auto& C:GEngine->GetWorldContexts())
            if(C.WorldType==EWorldType::Game || C.WorldType==EWorldType::PIE){World=C.World();break;}
        if(!World || World->GetTimeSeconds()<10)
        {
            if(FPlatformTime::Seconds()-Started>75){Test->AddError(TEXT("No ready game world"));return true;}
            return false;
        }
        TActorIterator<ALaginaSanctuary> It(World);
        auto* P=UGameplayStatics::GetPlayerCharacter(World,0);
        auto* PC=UGameplayStatics::GetPlayerController(World,0);
        auto* V=World->GetGameViewport();
        if(!It || !P || !PC || !V || !It->GetTour()){Test->AddError(TEXT("Missing avatar-test dependencies"));return true;}
        auto* S=*It;auto* Tour=S->GetTour();auto* Move=P->GetCharacterMovement();
        const double Now=World->GetTimeSeconds();if(Now<Next)return false;
        auto Send=[&](const TCHAR* Fields){Tour->ServerMessage(FString(TEXT("{\"type\":\"avatar-command\","))+Fields+TEXT("}"));};
        auto Reset=[&]()
        {
            S->StopWalking();PC->FlushPressedKeys();S->SetFirstPerson(true);
            P->SetActorLocation(FVector(4500,2000,100),false,nullptr,ETeleportType::TeleportPhysics);
            PC->SetControlRotation(FRotator::ZeroRotator);
        };
        auto Key=[&](EInputEvent Event){PC->InputKey(FInputKeyEventArgs(V->Viewport,INPUTDEVICEID_NONE,EKeys::Up,Event,FPlatformTime::Cycles64()));};
        switch(Stage++)
        {
            case 0:
                Tour->End();S->StopWalking();OriginalSpeed=Move->MaxWalkSpeed;
                IgnoredInput=V->IgnoreInput();V->SetIgnoreInput(true);PC->SetIgnoreLookInput(true);
                Reset();Before=P->GetActorLocation();
                Send(TEXT("\"action\":\"move\",\"direction\":\"forward\",\"gait\":\"run\",\"distance_m\":3"));
                Test->TestEqual(TEXT("Running doubles the normal walking limit"),Move->MaxWalkSpeed,2*OriginalSpeed);
                Next=Now+2;break;
            case 1:
                Test->TestFalse(TEXT("Measured run stops automatically"),S->IsVoiceWalking());
                Test->TestTrue(TEXT("Three-metre run reaches requested distance"),FMath::IsNearlyEqual(FVector::Dist2D(Before,P->GetActorLocation()),300.,20.));
                Test->TestEqual(TEXT("Measured run restores walk speed"),Move->MaxWalkSpeed,OriginalSpeed);
                Test->AddInfo(FString::Printf(TEXT("Measured run: %.1f cm"),FVector::Dist2D(Before,P->GetActorLocation())));
                Reset();Send(TEXT("\"action\":\"move\",\"direction\":\"forward_right\",\"gait\":\"run\""));Next=Now+.6;break;
            case 2:
                Test->TestTrue(TEXT("Diagonal running reaches run speed"),P->GetVelocity().Size2D()>OriginalSpeed*1.8);
                Send(TEXT("\"action\":\"pace\",\"gait\":\"walk\""));
                Test->TestEqual(TEXT("Slowing down restores walking pace"),Move->MaxWalkSpeed,OriginalSpeed);
                Send(TEXT("\"action\":\"pace\",\"gait\":\"run\""));
                S->OnTranscript(TEXT("Fermati!"),false);
                Test->TestFalse(TEXT("Interim Italian stop ends the run"),S->IsVoiceWalking());
                Test->TestEqual(TEXT("Interim stop restores speed"),Move->MaxWalkSpeed,OriginalSpeed);
                Reset();Send(TEXT("\"action\":\"move\",\"direction\":\"forward\",\"gait\":\"run\""));
                Key(IE_Pressed);Next=Now+.6;break;
            case 3:
                Test->TestFalse(TEXT("Arrow key takes over voice running"),S->IsVoiceWalking());
                Test->TestEqual(TEXT("Arrow key restores normal walking limit"),Move->MaxWalkSpeed,OriginalSpeed);
                Test->TestTrue(TEXT("Arrow key actually walks at normal pace"),FMath::IsNearlyEqual(P->GetVelocity().Size2D(),double(OriginalSpeed),10.));
                Key(IE_Released);Reset();Next=Now+.2;break;
            case 4:
                Send(TEXT("\"action\":\"move\",\"direction\":\"forward\""));
                Send(TEXT("\"action\":\"turn\",\"yaw\":45,\"pitch\":20"));Next=Now+.5;break;
            case 5:
                Test->TestTrue(TEXT("Voice turn preserves ongoing movement"),S->IsVoiceWalking());
                Test->TestTrue(TEXT("Requested relative yaw applied"),FMath::Abs(FMath::FindDeltaAngleDegrees(45.,PC->GetControlRotation().Yaw))<2);
                Test->TestTrue(TEXT("Requested pitch applied"),FMath::Abs(FRotator::NormalizeAxis(PC->GetControlRotation().Pitch)-20)<2);
                Send(TEXT("\"action\":\"level_view\""));Next=Now+.3;break;
            case 6:
                Test->TestTrue(TEXT("Voice levels the gaze"),FMath::Abs(FRotator::NormalizeAxis(PC->GetControlRotation().Pitch))<2);
                Send(TEXT("\"action\":\"stop\""));Yaw=PC->GetControlRotation().Yaw;
                Send(TEXT("\"action\":\"continuous_turn\",\"yaw\":35"));Next=Now+.6;break;
            case 7:
                Test->TestTrue(TEXT("Continuous look rotates the view"),FMath::FindDeltaAngleDegrees(Yaw,PC->GetControlRotation().Yaw)>15);
                Send(TEXT("\"action\":\"stop_looking\""));Yaw=PC->GetControlRotation().Yaw;Next=Now+.3;break;
            case 8:
                Test->TestTrue(TEXT("Stop looking holds the view"),FMath::Abs(FMath::FindDeltaAngleDegrees(Yaw,PC->GetControlRotation().Yaw))<1);
                Reset();Next=Now+.5;break;
            case 9:
                Before=P->GetActorLocation();Send(TEXT("\"action\":\"jump\""));Next=Now+.2;break;
            case 10:
                Test->TestTrue(TEXT("Voice jump lifts the real pawn"),P->GetActorLocation().Z>Before.Z+5);
                Send(TEXT("\"action\":\"view\",\"mode\":\"third_person\""));Test->TestFalse(TEXT("Third person by wire"),S->IsFirstPerson());
                Send(TEXT("\"action\":\"view\",\"mode\":\"first_person\""));Test->TestTrue(TEXT("First person by wire"),S->IsFirstPerson());
                Send(TEXT("\"action\":\"view\",\"mode\":\"map\""));Test->TestTrue(TEXT("Map by wire"),S->bOverview);
                Send(TEXT("\"action\":\"view\",\"mode\":\"avatar\""));Test->TestFalse(TEXT("Return from map by wire"),S->bOverview);
                Send(TEXT("\"action\":\"help\",\"mode\":\"show\""));Test->TestTrue(TEXT("Show controls by wire"),S->bShowMap);
                Send(TEXT("\"action\":\"help\",\"mode\":\"hide\""));Test->TestFalse(TEXT("Hide controls by wire"),S->bShowMap);
                Send(TEXT("\"action\":\"detail\",\"mode\":\"index\",\"index\":5"));Next=Now+.5;break;
            case 11:
                Test->TestTrue(TEXT("Detail camera selected"),PC->GetViewTarget()!=P);
                Send(TEXT("\"action\":\"view\",\"mode\":\"avatar\""));Next=Now+.5;break;
            case 12:
                Test->TestTrue(TEXT("Return from detail camera"),PC->GetViewTarget()==P);
                Send(TEXT("\"action\":\"pointer\",\"mode\":\"release\""));Test->TestTrue(TEXT("Release pointer by wire"),S->IsPointerReleased());
                Send(TEXT("\"action\":\"pointer\",\"mode\":\"capture\""));Test->TestFalse(TEXT("Recapture pointer by wire"),S->IsPointerReleased());
                V->SetIgnoreInput(true);Reset();Next=Now+.4;break;
            case 13:
                Send(TEXT("\"action\":\"go_to\",\"destination\":\"altar\",\"gait\":\"run\""));
                Test->TestTrue(TEXT("Named destination starts a valid route"),S->bWalking);
                Test->TestEqual(TEXT("Named route can run"),Move->MaxWalkSpeed,2*OriginalSpeed);
                RouteStarted=Now;Next=Now+.2;break;
            case 14:
                if(S->bWalking && Now-RouteStarted<20){--Stage;Next=Now+.2;return false;}
                Test->TestFalse(TEXT("Named route completes"),S->bWalking);
                Test->TestTrue(TEXT("Named route arrived at the altar"),S->Status.StartsWith(TEXT("Arrived at")));
                Test->TestEqual(TEXT("Route arrival restores walking speed"),Move->MaxWalkSpeed,OriginalSpeed);
                Reset();Send(TEXT("\"action\":\"move\",\"direction\":\"forward\",\"gait\":\"run\""));
                S->OnVoiceError(TEXT("test disconnect"));Test->TestFalse(TEXT("Disconnect cancels voice run"),S->IsVoiceWalking());
                Test->TestEqual(TEXT("Disconnect restores speed"),Move->MaxWalkSpeed,OriginalSpeed);
                Tour->Start();Tour->Pause();Stop=Tour->GetStop();
                Send(TEXT("\"action\":\"move\",\"direction\":\"forward\",\"gait\":\"run\""));
                Test->TestFalse(TEXT("Active tour rejects delayed free movement"),S->IsVoiceWalking());
                Tour->ServerMessage(TEXT("{\"type\":\"tour-command\",\"text\":\"move forward\"}"));
                Test->TestFalse(TEXT("Active tour also rejects legacy free movement"),S->IsVoiceWalking());
                Test->TestEqual(TEXT("Pending tour stop is preserved"),Tour->GetStop(),Stop);
                Tour->End();S->StopWalking();PC->FlushPressedKeys();PC->SetIgnoreLookInput(false);V->SetIgnoreInput(IgnoredInput);
                P->SetActorLocation(S->PlayerStart,false,nullptr,ETeleportType::TeleportPhysics);PC->SetControlRotation(FRotator(0,S->StartYaw,0));
                return true;
        }
        return false;
    }
private:
    FAutomationTestBase* Test;int32 Stage=0;
    double Started=FPlatformTime::Seconds(),Next=0,RouteStarted=0,Yaw=0;
    float OriginalSpeed=0;bool IgnoredInput=false;FVector Before;FString Stop;
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaAvatarControlsTest,"Lagina.Controls.AvatarNavigation",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaAvatarControlsTest::RunTest(const FString&)
{
    FAutomationTestFramework::Get().EnqueueLatentCommand(MakeShared<FLaginaAvatarControls>(this));return true;
}
#endif
