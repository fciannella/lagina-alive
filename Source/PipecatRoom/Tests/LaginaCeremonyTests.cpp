// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaSanctuary.h"
#include "../LaginaCeremony.h"
#include "../LaginaTour.h"
#include "../RoomCharacter.h"
#include "../LaginaAvatarCommands.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/PlayerController.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "Dom/JsonObject.h"

class FLaginaCeremonyCheck final:public IAutomationLatentCommand
{
public:
    explicit FLaginaCeremonyCheck(FAutomationTestBase* T):Test(T){}
    bool Update() override
    {
        UWorld* W=nullptr;for(const auto& C:GEngine->GetWorldContexts())if(C.WorldType==EWorldType::Game || C.WorldType==EWorldType::PIE){W=C.World();break;}
        if(!W || W->GetTimeSeconds()<14){if(FPlatformTime::Seconds()-Start>110){Test->AddError(TEXT("Sanctuary not ready"));return true;}return false;}
        TActorIterator<ALaginaSanctuary> It(W);if(!It){Test->AddError(TEXT("No sanctuary"));return true;}
        auto* S=*It;auto* C=S->GetCeremony();auto* PC=UGameplayStatics::GetPlayerController(W,0);
        const double Now=W->GetTimeSeconds();
        if(Stage==2 && C->GetMembers().Num())
        {
            const FVector At=C->GetMembers()[0].Person->GetActorLocation();
            const double Dt=Now-LastTime;if(Dt>0 && !Last.IsZero())MaxSpeed=FMath::Max(MaxSpeed,FVector::Dist2D(At,Last)/Dt);
            Last=At;LastTime=Now;++Frames;FrameSum+=W->GetDeltaSeconds();
        }
        if(Now<Next)return false;
        auto Capture=[&](const TCHAR* Name){FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir()/Name,false,false);};
        switch(Stage++)
        {
            case 0:
            {
                S->GetTour()->End();S->StopWalking();PC->SetIgnoreMoveInput(true);PC->SetIgnoreLookInput(true);
                C->SaveFile=FPaths::ProjectSavedDir()/TEXT("LaginaCeremonyTestFruit.json");
                Test->TestTrue(TEXT("Complete procession paths are available"),C->Procession(TEXT("start")));
                if(C->GetMembers().Num()!=11){Test->AddError(TEXT("Expected 11 participants"));return true;}
                Test->TestTrue(TEXT("Procession selects moonlight"),S->IsNightMode());
                Before=C->GetMembers()[0].Person->GetActorLocation();
                const FVector Pos(6200,4800,480),Aim(5750,5350,370);
                Camera=W->SpawnActor<ACameraActor>(Pos,(Aim-Pos).Rotation());Camera->GetCameraComponent()->SetFieldOfView(65);Camera->GetCameraComponent()->bConstrainAspectRatio=false;PC->SetViewTarget(Camera.Get());
                Next=Now+8;break;
            }
            case 1:Last=C->GetMembers()[0].Person->GetActorLocation();LastTime=Now;Next=Now+12;break;
            case 2:
                Test->TestTrue(TEXT("Key bearer physically walks"),FVector::Dist2D(Before,Last)>650);
                Test->TestTrue(TEXT("No per-frame position teleports"),MaxSpeed<180);
                Test->AddInfo(FString::Printf(TEXT("Procession fps %.1f; peak locomotion %.1f cm/s"),Frames/FMath::Max(FrameSum,.001),MaxSpeed));
                Test->TestTrue(TEXT("Pause supported"),C->Procession(TEXT("pause")));Before=Last;
                Camera->SetActorLocation(Last+FVector(-400,-450,90));Camera->SetActorRotation((Last+FVector(0,0,25)-Camera->GetActorLocation()).Rotation());
                Next=Now+3;break;
            case 3:
                Test->TestTrue(TEXT("Paused cast remains still"),FVector::Dist2D(Before,C->GetMembers()[0].Person->GetActorLocation())<3);
                Capture(TEXT("LaginaProcessionReview.png"));Next=Now+1;break;
            case 4:
                Test->TestTrue(TEXT("Resume supported"),C->Procession(TEXT("resume")));
                Test->TestTrue(TEXT("Place fruit on altar"),C->PlaceFruit(TEXT("altar"),3));
                Test->TestEqual(TEXT("Three fruits placed"),C->FruitCount(),3);
                Test->TestTrue(TEXT("Reload saved arrangement"),C->LoadFruit());Test->TestEqual(TEXT("No duplication on reload"),C->FruitCount(),3);
                Test->TestFalse(TEXT("Unsupported object target rejected"),C->PlaceFruit(TEXT("sky"),1));
                Test->TestFalse(TEXT("Unbounded count rejected"),C->PlaceFruit(TEXT("altar"),100));
                Camera->SetActorLocation(FVector(4835,-995,320));Camera->SetActorRotation((FVector(4835,-936,298)-Camera->GetActorLocation()).Rotation());Camera->GetCameraComponent()->SetFieldOfView(40);
                Next=Now+6;break;
            case 5:
                Test->TestTrue(TEXT("Place on the surface under the gaze"),C->PlaceFruit(TEXT("there"),1));
                Test->TestEqual(TEXT("Gaze placement adds one fruit"),C->FruitCount(),4);
                Test->TestTrue(TEXT("Undo only the gaze batch"),C->UndoFruit());
                Test->TestEqual(TEXT("Earlier altar batch survives undo"),C->FruitCount(),3);
                Capture(TEXT("LaginaPomegranateNightReview.png"));Next=Now+1;break;
            case 6:S->SetNightMode(false);Next=Now+8;break;
            case 7:Capture(TEXT("LaginaPomegranateDayReview.png"));Next=Now+1;break;
            case 8:
                Test->TestTrue(TEXT("Undo batch"),C->UndoFruit());Test->TestEqual(TEXT("Batch removed"),C->FruitCount(),0);
                Test->TestTrue(TEXT("Reload empty arrangement"),C->LoadFruit());Test->TestEqual(TEXT("Deletion persists"),C->FruitCount(),0);
                S->SetNightMode(true);Camera->GetCameraComponent()->SetFieldOfView(70);
                Camera->SetActorLocation(FVector(3900,1200,220));Camera->SetActorRotation(FRotator(0,55,0));
                ArrivalDeadline=Now+210;Next=Now+10;break;
            default:
                if(C->GetPhase()==TEXT("walking") && Now<ArrivalDeadline){Next=Now+10;return false;}
                Test->AddInfo(FString::Printf(TEXT("Final procession phase: %s"),*C->GetPhase()));
                for(const auto& M:C->GetMembers())Test->AddInfo(FString::Printf(TEXT("Participant %s: step %d/%d at %s arrived %d"),*M.Person->GetId(),M.Next,M.Path.Num(),*M.Person->GetActorLocation().ToString(),M.bArrived));
                Test->TestEqual(TEXT("All participants complete sanctuary arrival"),C->GetPhase(),FString(TEXT("assembled")));
                C->Procession(TEXT("stop"));Test->TestEqual(TEXT("Cast cleaned up"),C->GetMembers().Num(),0);
                IFileManager::Get().Delete(*C->SaveFile);PC->SetIgnoreMoveInput(false);PC->SetIgnoreLookInput(false);S->SetFirstPerson(true);
                if(Camera.IsValid())Camera->Destroy();return true;
        }
        return false;
    }
private:
    FAutomationTestBase* Test;int Stage=0,Frames=0;double Start=FPlatformTime::Seconds(),Next=0,LastTime=0,FrameSum=0,MaxSpeed=0,ArrivalDeadline=0;
    FVector Before,Last;TWeakObjectPtr<ACameraActor> Camera;
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaCeremonyTest,"Lagina.Ceremony.Runtime",(EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaCeremonyTest::RunTest(const FString&)
{FAutomationTestFramework::Get().EnqueueLatentCommand(MakeShared<FLaginaCeremonyCheck>(this));return true;}
#endif
