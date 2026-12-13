// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaPopulation.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Materials/MaterialInterface.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"

class FLaginaPopulationLife final : public IAutomationLatentCommand
{
public:
    explicit FLaginaPopulationLife(FAutomationTestBase* T):Test(T){}
    bool Update() override
    {
        UWorld* World=nullptr;
        for(const auto& C:GEngine->GetWorldContexts())
            if(C.WorldType==EWorldType::Game || C.WorldType==EWorldType::PIE){World=C.World();break;}
        if(!World || World->GetTimeSeconds()<15)
        {if(FPlatformTime::Seconds()-Started>90){Test->AddError(TEXT("No ready world"));return true;}return false;}
        TActorIterator<ALaginaPopulation> It(World);auto* Population=It?*It:nullptr;
        if(!Population || !Population->IsReady()){Test->AddError(TEXT("Population failed to initialize on navigation"));return true;}
        if(Next<0)
        {
            const bool bPopulationArt = FPackageName::DoesPackageExist(TEXT("/Game/Lagina/Population/VisitorWoman/SK_VisitorWoman"));
            const bool bGoatArt = FPackageName::DoesPackageExist(TEXT("/Game/Lagina/Population/Goat/SK_Goat"));
            Test->TestEqual(TEXT("Authored visitor count"),Population->GetPeople().Num(),18);
            Test->TestEqual(TEXT("Small outer-approach animal group"),Population->GetAnimals().Num(),3);
            TSet<FString> Appearances;
            for(auto P:Population->GetPeople())
            {
                Appearances.Add(P->Appearance);Before.Add(P.Get(),P->GetActorLocation());
                Test->TestEqual(TEXT("People do not obstruct visitor or guide"),P->GetCapsuleComponent()->GetCollisionResponseToChannel(ECC_Pawn),ECR_Ignore);
                auto* M=P->GetMesh()->GetSkeletalMeshAsset();
                Test->TestNotNull(TEXT("Visitor has a character mesh"),M);
                if (bPopulationArt)
                {
                    Test->TestTrue(TEXT("Human appearance loaded"),P->HasAppearance());
                }
                if(bPopulationArt && M)
                {
                    Test->TestTrue(TEXT("Adult character scale"),M->GetBounds().BoxExtent.Z>70 && M->GetBounds().BoxExtent.Z<120);
                    bool bMantle=false,bBeard=false,bEyes=false;
                    for(const auto& Slot:M->GetMaterials())
                    {
                        Test->TestNotNull(TEXT("Population material saved"),Slot.MaterialInterface.Get());
                        if(Slot.MaterialInterface)
                        {
                            const FString Name=Slot.MaterialInterface->GetName();
                            bMantle|=Name.Contains(TEXT("Mantle"));bBeard|=Name.Contains(TEXT("Beard"));
                            bEyes|=Name.Contains(TEXT("low-poly"));
                        }
                    }
                    Test->TestTrue(TEXT("Eyes have their own material"),bEyes);
                    if(P->Appearance==TEXT("ElderMan") || P->Appearance==TEXT("RobedMan"))
                        Test->TestTrue(TEXT("Robed men retain cloak and beard assets"),bMantle && bBeard);
                }
                Test->TestTrue(TEXT("Locomotion active"),P->GetMesh()->GetSingleNodeInstance() && P->GetMesh()->GetSingleNodeInstance()->GetCurrentAsset());
            }
            Test->TestEqual(TEXT("Five distinct human meshes"),Appearances.Num(),5);
            for(auto A:Population->GetAnimals())
            {
                if (bGoatArt)
                {
                    Test->TestNotNull(TEXT("Goat mesh loaded"),A->GetBody()->GetSkeletalMeshAsset());
                    Test->TestTrue(TEXT("Goat animation playing"),A->GetBody()->GetSingleNodeInstance() && A->GetBody()->GetSingleNodeInstance()->GetCurrentAsset());
                }
                Test->TestTrue(TEXT("Livestock stays outside the ceremonial core"),A->GetActorLocation().Y>5900);
            }
            OriginalDilation=UGameplayStatics::GetGlobalTimeDilation(World);
            UGameplayStatics::SetGlobalTimeDilation(World,4);Next=World->GetTimeSeconds()+65;return false;
        }
        if(World->GetTimeSeconds()<Next)return false;
        int32 Walkers=0;
        for(auto P:Population->GetPeople())
        {
            if(P->Stops.Num()>1)
            {
                ++Walkers;
                Test->TestTrue(*(P->GetId()+TEXT(" completes a walk or advances along its path")),
                    P->CompletedWalks>0 || FVector::Dist2D(Before.FindChecked(P.Get()),P->GetActorLocation())>150);
            }
            FHitResult Hit;FCollisionQueryParams Query(SCENE_QUERY_STAT(PopulationTest),false,P.Get());
            const FVector Feet=P->GetActorLocation()-FVector(0,0,P->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
            const bool Ground=World->LineTraceSingleByChannel(Hit,Feet+FVector(0,0,20),Feet-FVector(0,0,60),ECC_WorldStatic,Query);
            Test->TestTrue(*(P->GetId()+TEXT(" remains on the ground")),Ground && FMath::Abs(Feet.Z-Hit.ImpactPoint.Z)<20);
        }
        Test->TestTrue(TEXT("Several independent walking routines"),Walkers>=7);
        for(auto A:Population->GetAnimals())Test->TestTrue(TEXT("Goat alternates browsing with walking"),A->CompletedWalks>0);
        UGameplayStatics::SetGlobalTimeDilation(World,OriginalDilation);return true;
    }
private:
    FAutomationTestBase* Test;
    double Started=FPlatformTime::Seconds(),Next=-1;
    float OriginalDilation=1;
    TMap<ALaginaVisitor*,FVector> Before;
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaPopulationTest,"Lagina.Population.LivingSanctuary",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaPopulationTest::RunTest(const FString&)
{FAutomationTestFramework::Get().EnqueueLatentCommand(MakeShared<FLaginaPopulationLife>(this));return true;}
#endif
