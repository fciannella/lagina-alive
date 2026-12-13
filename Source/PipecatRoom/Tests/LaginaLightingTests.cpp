// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaSanctuary.h"
#include "../LaginaLighting.h"
#include "../LaginaTour.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"

class FLaginaNightCheck final : public IAutomationLatentCommand
{
public:
    explicit FLaginaNightCheck(FAutomationTestBase* T):Test(T){}
    bool Update() override
    {
        UWorld* World=nullptr;
        for(const auto& C:GEngine->GetWorldContexts())if(C.WorldType==EWorldType::Game || C.WorldType==EWorldType::PIE){World=C.World();break;}
        if(!World || World->GetTimeSeconds()<12)
        {if(FPlatformTime::Seconds()-Started>100){Test->AddError(TEXT("No ready sanctuary"));return true;}return false;}
        TActorIterator<ALaginaSanctuary> It(World);if(!It){Test->AddError(TEXT("No sanctuary"));return true;}
        auto* S=*It;auto* PC=UGameplayStatics::GetPlayerController(World,0);auto* Tour=S->GetTour();
        const double Now=World->GetTimeSeconds();
        if(Stage==2 && Now>=Next-5){FrameSum+=World->GetDeltaSeconds();++Frames;}
        if(Now<Next)return false;
        auto Send=[&](const TCHAR* Mode)
        {auto D=MakeShared<FJsonObject>();D->SetStringField(TEXT("action"),TEXT("lighting"));D->SetStringField(TEXT("mode"),Mode);return S->ApplyAvatarCommand(D);};
        auto Capture=[&](const TCHAR* Name){FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir()/Name,false,false);};
        switch(Stage++)
        {
            case 0:
            {
                auto* Lighting=S->FindComponentByClass<ULaginaLighting>();
                Test->TestNotNull(TEXT("Runtime lighting component"),Lighting);
                Test->TestTrue(TEXT("Torch fixtures distributed across the sanctuary"),Lighting && Lighting->TorchCount()==27);
                Test->TestNotNull(TEXT("Procedural flame material exists"),LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Lagina/Lighting/M_TorchFlame.M_TorchFlame")));
                Test->TestNotNull(TEXT("Procedural moon and stars material exists"),LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Lagina/Lighting/M_NightSky.M_NightSky")));
                Tour->End();S->GoTo(TEXT("altar"));Test->TestTrue(TEXT("A route is active before changing scenery"),S->bWalking);
                auto Journey=MakeShared<FJsonObject>();Journey->SetStringField(TEXT("type"),TEXT("avatar-plan"));
                Journey->SetStringField(TEXT("request_id"),TEXT("night-check-journey"));
                Journey->SetNumberField(TEXT("epoch"),S->AvatarState()->GetNumberField(TEXT("epoch")));
                auto Go=MakeShared<FJsonObject>();Go->SetStringField(TEXT("action"),TEXT("go_to"));Go->SetStringField(TEXT("destination"),TEXT("altar"));
                Journey->SetArrayField(TEXT("actions"),{MakeShared<FJsonValueObject>(Go)});
                Test->TestTrue(TEXT("Pending movement plan accepted"),S->ApplyAvatarPlan(Journey));
                auto LightPlan=MakeShared<FJsonObject>();LightPlan->SetStringField(TEXT("type"),TEXT("avatar-plan"));
                LightPlan->SetStringField(TEXT("request_id"),TEXT("night-check-scenery"));
                LightPlan->SetNumberField(TEXT("epoch"),S->AvatarState()->GetNumberField(TEXT("epoch")));
                auto Night=MakeShared<FJsonObject>();Night->SetStringField(TEXT("action"),TEXT("lighting"));Night->SetStringField(TEXT("mode"),TEXT("night"));
                LightPlan->SetArrayField(TEXT("actions"),{MakeShared<FJsonValueObject>(Night)});
                Test->TestTrue(TEXT("Lighting-only plan accepted"),S->ApplyAvatarPlan(LightPlan));
                Test->TestEqual(TEXT("Scenery plan retains navigation owner"),S->AvatarState()->GetStringField(TEXT("active_request")),FString(TEXT("night-check-journey")));
                Test->TestTrue(TEXT("Night accepted by native structured control"),Send(TEXT("night")));
                Test->TestTrue(TEXT("Lighting preserves current navigation"),S->bWalking);
                Test->TestTrue(TEXT("Authoritative state reports night"),S->AvatarState()->GetStringField(TEXT("lighting"))==TEXT("night"));
                Test->TestFalse(TEXT("Invalid lighting mode rejected"),Send(TEXT("dusk")));
                S->StopWalking();Tour->Start();Tour->Pause();const FString Stop=Tour->GetStop();
                Send(TEXT("day"));Test->TestFalse(TEXT("Day command works during a tour"),S->IsNightMode());
                Send(TEXT("toggle"));Test->TestTrue(TEXT("Toggle restores night during a tour"),S->IsNightMode());
                Test->TestEqual(TEXT("Lighting does not skip the pending tour stop"),Tour->GetStop(),Stop);
                Test->TestTrue(TEXT("Lighting preserves the active tour"),Tour->IsActive());
                TArray<UPointLightComponent*> Lights;S->GetComponents(Lights);
                for(auto* Light:Lights)Test->TestTrue(TEXT("Torch lights enabled at night"),Light->IsVisible());
                Send(TEXT("day"));for(auto* Light:Lights)Test->TestFalse(TEXT("Torch lights disabled in daylight"),Light->IsVisible());
                Send(TEXT("night"));Tour->End();PC->SetIgnoreLookInput(true);PC->SetIgnoreMoveInput(true);
                const FVector At(2900,2300,240),Aim(0,0,1100);
                Camera=World->SpawnActor<ACameraActor>(At,(Aim-At).Rotation());Camera->GetCameraComponent()->SetFieldOfView(70);Camera->GetCameraComponent()->bConstrainAspectRatio=false;
                PC->SetViewTarget(Camera.Get());Next=Now+12;break;
            }
            case 1:Next=Now+5;break;
            case 2:
                Capture(TEXT("LaginaNightTemple.png"));
                Test->AddInfo(FString::Printf(TEXT("Night view average: %.1f fps (%d frames)"),Frames/FMath::Max(FrameSum,.001),Frames));
                Next=Now+1;break;
            case 3:S->ShowDetail(13);Next=Now+7;break;
            case 4:Capture(TEXT("LaginaNightEntrance.png"));Next=Now+1;break;
            case 5:Send(TEXT("day"));Next=Now+8;break;
            case 6:Capture(TEXT("LaginaDayEntrance.png"));Next=Now+1;break;
            default:
                PC->SetIgnoreLookInput(false);PC->SetIgnoreMoveInput(false);S->SetFirstPerson(true);
                if(Camera.IsValid())Camera->Destroy();return true;
        }
        return false;
    }
private:
    FAutomationTestBase* Test;int32 Stage=0,Frames=0;
    double Started=FPlatformTime::Seconds(),Next=0,FrameSum=0;
    TWeakObjectPtr<ACameraActor> Camera;
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaNightTest,"Lagina.Lighting.Night",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaNightTest::RunTest(const FString&)
{FAutomationTestFramework::Get().EnqueueLatentCommand(MakeShared<FLaginaNightCheck>(this));return true;}
#endif
