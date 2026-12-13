// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaSanctuary.h"
#include "../LaginaTour.h"
#include "../RoomCharacter.h"
#include "../LaginaGuideCharacter.h"
#include "../RoomCharacterAnim.h"
#include "../LaginaMetaHumanFaceAnim.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

class FLaginaTourWalk final : public IAutomationLatentCommand
{
public:
    explicit FLaginaTourWalk(FAutomationTestBase* InTest):Test(InTest){}
    bool Update() override
    {
        UWorld* World=nullptr;
        for(const FWorldContext& C:GEngine->GetWorldContexts())
            if(C.WorldType==EWorldType::Game || C.WorldType==EWorldType::PIE) {World=C.World();break;}
        if(!World || World->GetTimeSeconds()<10)
        {if(FPlatformTime::Seconds()-Started>70){Test->AddError(TEXT("No ready game world"));return true;}return false;}
        TActorIterator<ALaginaSanctuary> It(World);auto* S=It?*It:nullptr;
        auto* P=UGameplayStatics::GetPlayerCharacter(World,0);
        auto* PC=UGameplayStatics::GetPlayerController(World,0);
        if(!S || !P || !PC || !S->GetTour()) {Test->AddError(TEXT("Tour dependencies missing"));return true;}
        auto* Tour=S->GetTour();const double Now=World->GetTimeSeconds();
        if(Step==0)
        {
            S->StopWalking();P->SetActorLocation(S->PlayerStart,false,nullptr,ETeleportType::TeleportPhysics);
            PC->SetControlRotation(FRotator(0,S->StartYaw,0));
            S->Command(TEXT("Take me to the south gateway"));
            Test->TestTrue(TEXT("Specific south gateway command takes precedence over generic gateway"),
                S->bWalking && S->Status.Contains(TEXT("South gateway")));
            S->StopWalking();
            Tour->ServerMessage(TEXT("{\"type\":\"tour-service\",\"version\":2}"));
            S->Command(TEXT("start the guided tour"));
            Test->TestTrue(TEXT("Voice starts tour"),Tour->IsActive());
            if(!Tour->GetGuide()) {Test->AddError(TEXT("Guide did not spawn"));return true;}
            auto* Human=Cast<ALaginaGuideCharacter>(Tour->GetGuide());
            const bool bGuideArt =
                FPackageName::DoesPackageExist(TEXT("/Game/MetaHumans/Thaleia/BP_Thaleia")) ||
                FPackageName::DoesPackageExist(TEXT("/Game/Lagina/Characters/Thaleia/SK_Thaleia"));
            if (bGuideArt)
            {
                Test->TestTrue(TEXT("Thaleia uses the human character"),Human && Human->HasHumanAppearance());
            }
            else
            {
                Test->TestNotNull(TEXT("Thaleia has a template mesh"), Human ? Human->GetMesh()->GetSkeletalMeshAsset() : nullptr);
            }
            if(Human && Human->HasHumanAppearance())
            {
                auto* Mesh=Human->GetMesh()->GetSkeletalMeshAsset();
                auto* Anim=Cast<URoomCharacterAnim>(Human->GetMesh()->GetAnimInstance());
                Test->TestTrue(TEXT("Human mesh retains its locomotion animation"),Anim && Anim->GetCurrentAsset());
                for(const auto& Material:Mesh->GetMaterials())
                    Test->TestNotNull(TEXT("Human material binding is saved"),Material.MaterialInterface.Get());
                // MetaHuman's body and face are separate meshes.
                Test->TestTrue(TEXT("Human mesh has adult-scale bounds"),Mesh->GetBounds().BoxExtent.Z>60 && Mesh->GetBounds().BoxExtent.Z<110);
                if(Human->HasMetaHumanAppearance())
                {
                    auto* Face=Human->GetFaceMesh();
                    Test->TestNotNull(TEXT("MetaHuman facial mesh exists"),Face);
                    Test->TestNotNull(TEXT("MetaHuman RigLogic postprocess exists"),Face?Face->GetPostProcessInstance():nullptr);
                    auto* FacialAnim=Face?Cast<ULaginaMetaHumanFaceAnim>(Face->GetAnimInstance()):nullptr;
                    Test->TestTrue(TEXT("Face follows the guide body"),FacialAnim && FacialAnim->BodySource==Human->GetMesh());
                    TArray<USkeletalMeshComponent*> Components;
                    Human->GetComponents(Components);
                    bool bFoundCostume=false;
                    for(auto* Component:Components)
                        if(Component->GetFName()==TEXT("AncientClothing"))
                        {
                            bFoundCostume=Component->GetSkeletalMeshAsset()!=nullptr;
                            if(bFoundCostume)
                                for(const auto& Slot:Component->GetSkeletalMeshAsset()->GetMaterials())
                                    Test->TestNotNull(TEXT("Fitted costume material persists on disk"),Slot.MaterialInterface.Get());
                        }
                    Test->TestTrue(TEXT("MetaHuman wears the fitted ancient costume"),bFoundCostume);
                    if(FacialAnim)
                    {
                        Human->SetPerformance(1,true,false);Human->Tick(.05f);
                        Face->TickAnimation(.05f,false);Face->RefreshBoneTransforms();
                        Test->TestTrue(TEXT("RigLogic receives streamed speech jaw control"),FacialAnim->GetCurveValue(TEXT("CTRL_expressions_jawOpen"))>0);
                        Human->SetPerformance(0,false,true);Human->Tick(.2f);
                        Face->TickAnimation(.2f,false);Face->RefreshBoneTransforms();
                        Test->TestEqual(TEXT("Listening releases facial speech control"),FacialAnim->GetCurveValue(TEXT("CTRL_expressions_jawOpen")),0.f);
                    }
                }
                else
                {
                for(const FName Shape:{FName(TEXT("eyeBlinkLeft")),FName(TEXT("eyeBlinkRight")),FName(TEXT("jawOpen")),FName(TEXT("mouthSmileLeft")),FName(TEXT("mouthSmileRight"))})
                    Test->TestNotNull(TEXT("Human expression morph exists"),Mesh->FindMorphTarget(Shape));
                Human->SetPerformance(1,true,false);Human->Tick(.05f);
                Test->TestTrue(TEXT("Speech moves the mouth"),Human->GetMesh()->GetMorphTarget(TEXT("jawOpen"))>0);
                Human->SetPerformance(0,false,true);Human->Tick(.2f);
                Test->TestEqual(TEXT("Listening closes the mouth"),Human->GetMesh()->GetMorphTarget(TEXT("jawOpen")),0.f);
                }
            }
            Test->TestTrue(TEXT("Auto follow initially enabled"),Tour->IsFollowing());
            Test->TestFalse(TEXT("HUD remains hidden"),S->bShowMap);
            GuideBefore=Tour->GetGuide()->GetActorLocation();PBefore=P->GetActorLocation();
            S->Command(TEXT("stop"));
            Test->TestTrue(TEXT("Stop pauses tour while preserving follow preference"),Tour->IsPaused() && Tour->IsFollowing());
            Next=Now+1;Step=1;return false;
        }
        if(Step==1 && Now>=Next)
        {
            Test->TestTrue(TEXT("Paused guide stays put"),FVector::Dist2D(GuideBefore,Tour->GetGuide()->GetActorLocation())<5);
            Test->TestTrue(TEXT("Paused auto follow stays put"),FVector::Dist2D(PBefore,P->GetActorLocation())<5);
            S->Command(TEXT("Why did people go to the altar?"));
            Test->TestEqual(TEXT("Historical question does not change destination"),Tour->GetStop(),FString(TEXT("entrance")));
            const int32 PendingLeg=Tour->GetLeg();
            Tour->UserSpeaking();Tour->ServerMessage(TEXT("{\"type\":\"tour-question\"}"));
            S->Command(TEXT("next stop"));
            Test->TestEqual(TEXT("Next after a walking question retains pending destination"),Tour->GetStop(),FString(TEXT("entrance")));
            Test->TestEqual(TEXT("Next after a walking question retains same visit"),Tour->GetLeg(),PendingLeg);
            Tour->UserSpeaking();Tour->Resume();
            Test->TestEqual(TEXT("Repeated question/resume still retains visit"),Tour->GetLeg(),PendingLeg);
            Tour->Resume();UGameplayStatics::SetGlobalTimeDilation(World,4);LegStarted=Now;Step=2;return false;
        }
        if(Step==2)
        {
            if(Tour->GetStop()==TEXT("altar") && S->ProcessionalWay.Num()>1)
            {
                const FVector A=S->ProcessionalWay[0],B=S->ProcessionalWay.Last(),G=Tour->GetGuide()->GetActorLocation();
                const FVector Direction=(B-A).GetSafeNormal2D();
                const float Along=FVector::DotProduct(G-A,Direction);
                if(Along>0 && Along<FVector::Dist2D(A,B))
                {
                    const float Deviation=FVector::Dist2D(G,A+Direction*Along);
                    if(Deviation>PavedDeviation) {PavedDeviation=Deviation;PavedWorst=G;}
                }
            }
            if(Tour->IsPaused() || Now-LegStarted>180)
            {
                Test->AddError(FString::Printf(TEXT("Tour stalled at %s; guide %s player %s"),*Tour->GetStop(),*Tour->GetGuide()->GetActorLocation().ToString(),*P->GetActorLocation().ToString()));
                Tour->End();UGameplayStatics::SetGlobalTimeDilation(World,1);return true;
            }
            if(Tour->HasArrived())
            {
                if(Tour->GetStop()==TEXT("altar"))
                {
                    Test->AddInfo(FString::Printf(TEXT("Paved approach maximum deviation %.1f cm at %s"),PavedDeviation,*PavedWorst.ToString()));
                    Test->TestTrue(TEXT("Ceremonial leg stays on the four-metre paved approach"),PavedDeviation<200);
                }
                Test->AddInfo(TEXT("Guide and visitor reached ")+Tour->GetStop());
                Test->TestTrue(TEXT("Visitor stays with guide"),FVector::Dist2D(P->GetActorLocation(),Tour->GetGuide()->GetActorLocation())<450);
                const int32 PendingLeg=Tour->GetLeg();const FString PendingStop=Tour->GetStop();
                Test->TestFalse(TEXT("Arrival alone does not finish introduction"),Tour->HasExplainedStop());
                // Wrong-session speech and answers cannot complete this introduction.
                Tour->ServerMessage(TEXT("{\"type\":\"tour-narration\",\"session\":999,\"leg\":1}"));
                Tour->Speaking();Tour->Silent();
                Test->TestFalse(TEXT("Stale speech cannot complete visit"),Tour->HasExplainedStop());
                const FString Speech=FString::Printf(TEXT("{\"type\":\"tour-narration\",\"session\":1,\"leg\":%d}"),PendingLeg);
                Tour->ServerMessage(Speech);Tour->Speaking();Tour->UserSpeaking();Tour->Interrupted();Tour->Silent();
                Tour->ServerMessage(TEXT("{\"type\":\"tour-question\"}"));Tour->Speaking();Tour->Silent();
                Test->TestFalse(TEXT("Question answer does not finish interrupted introduction"),Tour->HasExplainedStop());
                Tour->Next();
                Test->TestEqual(TEXT("Next replays interrupted introduction at same stop"),Tour->GetStop(),PendingStop);
                Test->TestEqual(TEXT("Replay preserves visit identity"),Tour->GetLeg(),PendingLeg);
                Tour->ServerMessage(Speech);Tour->Speaking();Tour->Silent();
                Test->TestTrue(TEXT("Uninterrupted introduction completes stop"),Tour->HasExplainedStop());
                if(++Arrivals==S->Landmarks.Num())
                {
                    Tour->Visit(TEXT("entrance"));Tour->UserSpeaking();
                    S->Command(TEXT("skip this stop"));
                    Test->TestEqual(TEXT("Only explicit skip bypasses pending stop"),Tour->GetStop(),FString(TEXT("altar")));
                    S->Command(TEXT("stop following"));Test->TestFalse(TEXT("Manual walking option"),Tour->IsFollowing());
                    S->Command(TEXT("end the tour"));Test->TestFalse(TEXT("Tour ends"),Tour->IsActive());
                    Test->TestTrue(TEXT("Guide cleaned up"),Tour->GetGuide()==nullptr);
                    UGameplayStatics::SetGlobalTimeDilation(World,1);return true;
                }
                S->Command(TEXT("next stop"));LegStarted=Now;
            }
        }
        return false;
    }
private:
    FAutomationTestBase* Test;int32 Step=0,Arrivals=0;
    double Started=FPlatformTime::Seconds(),Next=0,LegStarted=0;
    float PavedDeviation=0;
    FVector PavedWorst=FVector::ZeroVector;
    FVector GuideBefore,PBefore;
};

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaTourTest,"Lagina.Tour.CompleteRoute",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaTourTest::RunTest(const FString&)
{
    FAutomationTestFramework::Get().EnqueueLatentCommand(MakeShared<FLaginaTourWalk>(this));return true;
}
#endif
