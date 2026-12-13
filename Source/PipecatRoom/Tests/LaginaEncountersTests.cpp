// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaSanctuary.h"
#include "../LaginaEncounters.h"
#include "../LaginaPopulation.h"
#include "../LaginaTour.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"
#include "NavigationSystem.h"

class FLaginaEncounterWalk final : public IAutomationLatentCommand
{
public:
    explicit FLaginaEncounterWalk(FAutomationTestBase* T):Test(T){}
    bool Update() override
    {
        UWorld* W=nullptr;for(const auto& C:GEngine->GetWorldContexts())if(C.WorldType==EWorldType::Game){W=C.World();break;}
        if(!W || W->GetTimeSeconds()<15){if(FPlatformTime::Seconds()-Started>90){Test->AddError(TEXT("No ready world"));return true;}return false;}
        TActorIterator<ALaginaSanctuary> I(W);auto* S=I?*I:nullptr;
        auto* P=UGameplayStatics::GetPlayerCharacter(W,0);auto* PC=UGameplayStatics::GetPlayerController(W,0);
        if(!S || !P || !PC){Test->AddError(TEXT("Missing encounter world"));return true;}
        auto* E=S->GetEncounters();if(!E){Test->AddError(TEXT("Missing encounter component"));return true;}
        const double Now=W->GetTimeSeconds();
        if(Step==0)
        {
            OriginalLocation=P->GetActorLocation();OriginalView=PC->GetControlRotation();
            for(TActorIterator<ALaginaVisitor> It(W);It;++It)if(It->GetId()==TEXT("court_visitor")){Who=*It;break;}
            if(!Who){Test->AddError(TEXT("No court visitor"));return true;}
            auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(W);bool Found=false;
            for(float Yaw:{0.f,90.f,180.f,270.f})
            {
                FNavLocation Spot;const FVector Goal=Who->GetActorLocation()+FRotator(0,Yaw,0).Vector()*230;
                if(Nav && Nav->ProjectPointToNavigation(Goal,Spot,FVector(100,100,300)))
                {
                    P->SetActorLocation(Spot.Location+FVector(0,0,95),false,nullptr,ETeleportType::TeleportPhysics);
                    PC->SetControlRotation((Who->GetActorLocation()-P->GetActorLocation()).Rotation());
                    if(E->FindCandidate()==Who){Found=true;break;}
                }
            }
            Test->TestTrue(TEXT("Nearby visible person can be selected"),Found);
            if(!Found){P->SetActorLocation(OriginalLocation);PC->SetControlRotation(OriginalView);return true;}
            PC->SetControlRotation(PC->GetControlRotation()+FRotator(0,180,0));
            Test->TestTrue(TEXT("Person behind visitor is not selected"),E->FindCandidate()!=Who);
            PC->SetControlRotation((Who->GetActorLocation()-P->GetActorLocation()).Rotation());
            E->Toggle();Test->TestTrue(TEXT("Interaction begins with chosen person"),E->GetPerson()==Who && Who->IsConversing());
            Test->TestFalse(TEXT("Encounter does not start guided tour"),S->GetTour()->IsActive());
            Position=Who->GetActorLocation();Next=Now+1.5;Step=1;return false;
        }
        if(Now<Next)return false;
        if(Step==1)
        {
            Test->TestTrue(TEXT("Person stands still during conversation"),FVector::Dist(Position,Who->GetActorLocation())<8);
            E->Toggle();Test->TestTrue(TEXT("Second interaction ends conversation"),!E->GetPerson() && !Who->IsConversing());
            Test->TestTrue(TEXT("Can speak to same person again"),E->Begin(Who));
            P->SetActorLocation(Who->GetActorLocation()+FVector(900,0,0),false,nullptr,ETeleportType::TeleportPhysics);
            Next=Now+.4;Step=2;return false;
        }
        if(Step==2)
        {
            Test->TestTrue(TEXT("Walking away releases conversation"),!E->GetPerson() && !Who->IsConversing());
            Test->TestFalse(TEXT("Cannot begin a conversation at a distance"),E->Begin(Who));
            Position=Who->GetActorLocation();Walks=Who->CompletedWalks;
            P->SetActorLocation(OriginalLocation);PC->SetControlRotation(OriginalView);
            Next=Now+18;Step=3;return false;
        }
        Test->TestTrue(TEXT("Person resumes original walking routine"),Who->CompletedWalks>Walks || FVector::Dist2D(Position,Who->GetActorLocation())>80);
        return true;
    }
private:
    FAutomationTestBase* Test;ALaginaVisitor* Who=nullptr;
    double Started=FPlatformTime::Seconds(),Next=0;int Step=0,Walks=0;
    FVector OriginalLocation,Position;FRotator OriginalView;
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaEncountersTest,"Lagina.Encounters.NearbyConversation",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaEncountersTest::RunTest(const FString&)
{FAutomationTestFramework::Get().EnqueueLatentCommand(MakeShared<FLaginaEncounterWalk>(this));return true;}
#endif
