// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaSanctuary.h"
#include "../LaginaTour.h"
#include "Dom/JsonObject.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "NavigationSystem.h"
#include "NavigationPath.h"
#include "Serialization/JsonSerializer.h"

class FLaginaPlannerFlow final : public IAutomationLatentCommand
{
public:
    explicit FLaginaPlannerFlow(FAutomationTestBase* InTest):Test(InTest){}
    bool Update() override
    {
        UWorld* W=nullptr;
        for(const auto& C:GEngine->GetWorldContexts())if(C.WorldType==EWorldType::Game || C.WorldType==EWorldType::PIE){W=C.World();break;}
        if(!W || W->GetTimeSeconds()<10)
        {if(FPlatformTime::Seconds()-Started>90){Test->AddError(TEXT("No ready world"));return true;}return false;}
        TActorIterator<ALaginaSanctuary> It(W);auto* P=UGameplayStatics::GetPlayerCharacter(W,0);
        auto* PC=UGameplayStatics::GetPlayerController(W,0);auto* V=W->GetGameViewport();
        if(!It || !P || !PC || !V){Test->AddError(TEXT("Missing planner-test dependencies"));return true;}
        auto* S=*It;const double Now=W->GetTimeSeconds();if(Now<Next)return false;
        auto State=[&](){return S->AvatarState();};
        auto Plan=[&](const TCHAR* Id,const TCHAR* Actions,int EpochOffset=0)
        {
            FString Json=FString::Printf(TEXT("{\"type\":\"avatar-plan\",\"request_id\":\"%s\",\"epoch\":%d,\"actions\":%s}"),Id,int(State()->GetNumberField(TEXT("epoch")))+EpochOffset,Actions);
            TSharedPtr<FJsonObject> D;FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),D);return S->ApplyAvatarPlan(D);
        };
        auto Done=[&](const TCHAR* Id)
        {return S->LastAvatarResult && S->LastAvatarResult->GetStringField(TEXT("request_id"))==Id && S->LastAvatarResult->GetStringField(TEXT("status"))==TEXT("completed");};
        auto Reset=[&](FVector Pos)
        {S->StopWalking();P->SetActorLocation(Pos,false,nullptr,ETeleportType::TeleportPhysics);PC->SetControlRotation(FRotator::ZeroRotator);};
        auto Cleanup=[&]()
        {S->GetTour()->End();S->StopWalking();V->SetIgnoreInput(IgnoreInput);PC->SetIgnoreLookInput(false);Reset(S->PlayerStart);PC->SetControlRotation(FRotator(0,S->StartYaw,0));};
        if(Stage>0 && Now-Began>85){Test->AddError(TEXT("Planner flow timeout"));Cleanup();return true;}
        switch(Stage++)
        {
            case 0:
                Began=Now;S->GetTour()->End();IgnoreInput=V->IgnoreInput();V->SetIgnoreInput(true);PC->SetIgnoreLookInput(true);
                S->SetFirstPerson(true);Reset(FVector(-350,0,250));Next=Now+.5;break;
            case 1:
            {
                auto D=State();Test->TestEqual(TEXT("Room containment identifies cella, not nearest landmark"),D->GetObjectField(TEXT("area"))->GetStringField(TEXT("id")),FString(TEXT("cella")));
                Test->TestTrue(TEXT("Room exposes its doorway exits"),D->GetObjectField(TEXT("area"))->GetArrayField(TEXT("exits")).Num()==2);
                FString Json;FJsonSerializer::Serialize(D.ToSharedRef(),TJsonWriterFactory<>::Create(&Json));
                FFileHelper::SaveStringToFile(Json,TEXT("/tmp/lagina-planner-world.json"));
                Test->TestFalse(TEXT("Invalid later step prevents the entire plan"),Plan(TEXT("bad"),TEXT("[{\"action\":\"move\",\"direction\":\"forward\",\"distance_m\":2},{\"action\":\"exec\"}]")));
                Test->TestFalse(TEXT("Invalid plan did not start moving"),S->IsVoiceWalking());
                Test->TestFalse(TEXT("Old epoch is rejected"),Plan(TEXT("old"),TEXT("[{\"action\":\"jump\"}]"),-1));
                Test->TestTrue(TEXT("Exit then turn sequence accepted"),Plan(TEXT("exit"),TEXT("[{\"action\":\"exit_area\",\"scope\":\"room\"},{\"action\":\"turn\",\"yaw\":-90}]")));
                Next=Now+.2;break;
            }
            case 2:
                if(!Paced)
                {
                    Paced=true;Test->TestTrue(TEXT("Faster updates the current route without losing its sequence"),Plan(TEXT("faster"),TEXT("[{\"action\":\"pace\",\"gait\":\"run\"}]")));
                }
                if(!Done(TEXT("exit"))){--Stage;Next=Now+.2;return false;}
                Test->TestEqual(TEXT("Doorway route actually exits the cella"),State()->GetObjectField(TEXT("area"))->GetStringField(TEXT("id")),FString(TEXT("portico")));
                Test->TestTrue(TEXT("Second step turns only after exit arrival"),FMath::Abs(FMath::FindDeltaAngleDegrees(-90.,PC->GetControlRotation().Yaw))<2);
                Test->TestFalse(TEXT("Duplicate request is not replayed"),Plan(TEXT("exit"),TEXT("[{\"action\":\"jump\"}]")));
                Test->TestTrue(TEXT("Leaving temple request accepted"),Plan(TEXT("outside"),TEXT("[{\"action\":\"exit_area\",\"scope\":\"building\"}]")));
                Next=Now+.2;break;
            case 3:
                if(!Done(TEXT("outside"))){--Stage;Next=Now+.2;return false;}
                Test->TestEqual(TEXT("Temple exit reaches open court"),State()->GetObjectField(TEXT("area"))->GetStringField(TEXT("id")),FString(TEXT("court")));
                Test->TestTrue(TEXT("Exit descends temple steps"),State()->GetArrayField(TEXT("position_m"))[2]->AsNumber()<.3);
                Reset(FVector(3811.348,-661.887,100));Next=Now+.5;break;
            case 4:
                Test->TestTrue(TEXT("Climb altar stairs request accepted"),Plan(TEXT("stairs"),TEXT("[{\"action\":\"go_to\",\"destination\":\"altar_platform\"}]")));
                Next=Now+.2;break;
            case 5:
                if(!Done(TEXT("stairs"))){--Stage;Next=Now+.2;return false;}
                Test->TestEqual(TEXT("Altar staircase reaches raised enclosure"),State()->GetObjectField(TEXT("area"))->GetStringField(TEXT("id")),FString(TEXT("altar_platform")));
                Test->TestTrue(TEXT("Avatar climbed to altar floor"),State()->GetArrayField(TEXT("position_m"))[2]->AsNumber()>1.65);
                Reset(FVector(4500,2000,100));Next=Now+.3;break;
            case 6:
                Test->TestTrue(TEXT("Cancellable sequence accepted"),Plan(TEXT("cancel"),TEXT("[{\"action\":\"move\",\"direction\":\"forward\",\"distance_m\":4},{\"action\":\"turn\",\"yaw\":90}]")));
                Next=Now+.3;break;
            case 7:
                S->OnTranscript(TEXT("Stop"),false);Before=P->GetActorLocation();Next=Now+1;break;
            case 8:
                Test->AddInfo(FString::Printf(TEXT("Displacement after stop: %.2f cm"),FVector::Dist2D(Before,P->GetActorLocation())));
                Test->TestTrue(TEXT("Stop prevents queued motion and drift"),FVector::Dist2D(Before,P->GetActorLocation())<5);
                Test->TestTrue(TEXT("Stop prevents the later queued turn"),FMath::Abs(FRotator::NormalizeAxis(PC->GetControlRotation().Yaw))<1);
                Test->TestEqual(TEXT("Cancellation result reported"),S->LastAvatarResult->GetStringField(TEXT("status")),FString(TEXT("cancelled")));
                Reset(FVector(-200,200,250));PC->SetControlRotation(FRotator(0,90,0));
                Test->TestTrue(TEXT("Blocked movement sequence accepted"),Plan(TEXT("blocked"),TEXT("[{\"action\":\"move\",\"direction\":\"forward\",\"distance_m\":5},{\"action\":\"turn\",\"yaw\":90}]")));
                Next=Now+3;break;
            case 9:
                Test->TestEqual(TEXT("Actual wall collision reports failure"),S->LastAvatarResult->GetStringField(TEXT("status")),FString(TEXT("failed")));
                Test->TestTrue(TEXT("Failed action prevents next queued turn"),FMath::Abs(FMath::FindDeltaAngleDegrees(90.,PC->GetControlRotation().Yaw))<1);
                S->GetTour()->Start();S->GetTour()->Pause();
                Test->TestFalse(TEXT("Active tour rejects a plan even with current epoch"),Plan(TEXT("tour"),TEXT("[{\"action\":\"jump\"}]")));
                Cleanup();return true;
        }
        return false;
    }
private:
    FAutomationTestBase* Test;int32 Stage=0;
    double Started=FPlatformTime::Seconds(),Next=0,Began=0;bool IgnoreInput=false,Paced=false;FVector Before;
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaPlannerFlowTest,"Lagina.Controls.MovementPlanner",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaPlannerFlowTest::RunTest(const FString&)
{
    FAutomationTestFramework::Get().EnqueueLatentCommand(MakeShared<FLaginaPlannerFlow>(this));return true;
}
#endif
