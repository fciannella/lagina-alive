// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaSanctuary.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"

// Walk the actual collision/navmesh: an available path alone does not establish
// that a capsule can negotiate curved steps, the stoa doorway or seating aisles.
class FLaginaCirculationWalk final : public IAutomationLatentCommand
{
public:
    explicit FLaginaCirculationWalk(FAutomationTestBase* InTest):Test(InTest){}
    bool Update() override
    {
        UWorld* World=nullptr;
        for(const FWorldContext& C:GEngine->GetWorldContexts())
            if(C.WorldType==EWorldType::Game || C.WorldType==EWorldType::PIE) {World=C.World();break;}
        if(!World || World->GetTimeSeconds()<12)
        {
            if(FPlatformTime::Seconds()-Started>70) {Test->AddError(TEXT("No ready sanctuary"));return true;}
            return false;
        }
        TActorIterator<ALaginaSanctuary> It(World);auto* S=It?*It:nullptr;
        auto* P=UGameplayStatics::GetPlayerCharacter(World,0);
        if(!S || !P) {Test->AddError(TEXT("Sanctuary/player missing"));return true;}
        const double Now=World->GetTimeSeconds();
        const FVector Stops[]={FVector(57.5,55.9,1.925),FVector(57.5,44.3,2.75),
            FVector(49.3,44.9,2.75),FVector(57.5,44.3,2.75),FVector(57.5,34,0),
            FVector(35,-6,0),FVector(43.9,-8.2,1.8),FVector(35,-6,0),
            FVector(-1.15,42.5,0),FVector(.5,51.5,2.75),
            FVector(89,-23.7,.3),FVector(94.6,-23.7,-.26),FVector(94.5,-19.5,-1.10),
            FVector(94.6,-23.7,-.26),FVector(94.5,-32.3,-2.22),
            FVector(94.6,-26.3,-.26),FVector(89,-26.3,.3)};
        const TCHAR* Names[]={TEXT("graded outer approach"),TEXT("three curved steps and portal"),
            TEXT("side doorway into stoa"),TEXT("return through side doorway"),TEXT("ten court steps"),
            TEXT("paved altar approach"),TEXT("altar stair and upper platform"),TEXT("altar descent"),
            TEXT("spectator seating approach"),TEXT("seating aisle to raised stoa"),
            TEXT("south stoa approach"),TEXT("south gateway first doorway and threshold steps"),
            TEXT("south gateway three west side steps"),TEXT("west stair ascent"),
            TEXT("south gateway seven east side steps"),TEXT("east stair ascent"),
            TEXT("south gateway second doorway back to stoa")};
        auto Finish=[&]()
        {
            S->StopWalking();S->Landmarks.SetNum(OriginalLandmarks);
            UGameplayStatics::SetGlobalTimeDilation(World,1);
            P->SetActorLocation(S->PlayerStart,false,nullptr,ETeleportType::TeleportPhysics);
            if(auto* PC=UGameplayStatics::GetPlayerController(World,0)) PC->SetControlRotation(FRotator(0,S->StartYaw,0));
        };
        if(Index<0)
        {
            OriginalLandmarks=S->Landmarks.Num();S->StopWalking();
            const float Feet=P->GetActorLocation().Z-P->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
            Test->TestTrue(TEXT("Initial spawn uses the configured raised approach"),
                FVector::Dist2D(P->GetActorLocation(),S->PlayerStart)<50 && FMath::Abs(Feet-(S->PlayerStart.Z-100))<25);
            P->SetActorLocation(FVector(5750,7400,120),false,nullptr,ETeleportType::TeleportPhysics);
            UGameplayStatics::SetGlobalTimeDilation(World,3);
            Index=0;Next=Now+1;return false;
        }
        if(Now<Next) return false;
        if(!bWalking)
        {
            FLaginaLandmark L;L.Id=TEXT("circulation-check");L.Name=Names[Index];
            L.Location=Stops[Index]*100;L.LookAt=L.Location+FVector(200,0,150);
            S->Landmarks.SetNum(OriginalLandmarks);S->Landmarks.Add(L);
            S->GoTo(L.Id);
            if(!S->bWalking)
            {Test->AddError(FString(TEXT("No complete route: "))+Names[Index]);Finish();return true;}
            bWalking=true;LegStarted=Now;return false;
        }
        if(Now-LegStarted>110)
        {
            Test->AddError(FString::Printf(TEXT("Walk timed out: %s at %s"),Names[Index],*P->GetActorLocation().ToString()));
            Finish();return true;
        }
        if(S->bWalking) return false;
        const FVector Target=Stops[Index]*100;
        const float Feet=P->GetActorLocation().Z-P->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        if(FVector::Dist2D(P->GetActorLocation(),Target)>100 || FMath::Abs(Feet-Target.Z)>35)
        {
            Test->AddError(FString::Printf(TEXT("Did not physically reach %s: position %s, feet %.1f, expected %s"),
                Names[Index],*P->GetActorLocation().ToString(),Feet,*Target.ToString()));
            Finish();return true;
        }
        Test->AddInfo(FString(TEXT("Walked: "))+Names[Index]);
        ++Index;bWalking=false;Next=Now+.2;
        if(Index==UE_ARRAY_COUNT(Stops)) {Finish();return true;}
        return false;
    }
private:
    FAutomationTestBase* Test;
    int32 Index=-1,OriginalLandmarks=0;
    bool bWalking=false;
    double Started=FPlatformTime::Seconds(),Next=0,LegStarted=0;
};

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaCirculationTest,"Lagina.Architecture.Circulation",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaCirculationTest::RunTest(const FString&)
{
    ADD_LATENT_AUTOMATION_COMMAND(FLaginaCirculationWalk(this));
    return true;
}
#endif
