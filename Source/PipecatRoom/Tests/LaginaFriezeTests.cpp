// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaSanctuary.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Misc/AutomationTest.h"
#include "Misc/CommandLine.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaFriezeTest,"Lagina.Architecture.Friezes",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)

bool FLaginaFriezeTest::RunTest(const FString&)
{
    if (!FPackageName::DoesPackageExist(TEXT("/Game/Lagina/Architecture/SM_Frieze_Altar_01")))
    {
        AddInfo(TEXT("Install the optional frieze art to run the relief placement check."));
        return true;
    }
    UWorld* World=nullptr;
    for(const auto& Context:GEngine->GetWorldContexts())
        if(Context.WorldType==EWorldType::Game || Context.WorldType==EWorldType::PIE) {World=Context.World();break;}
    if(!World) {AddError(TEXT("No sanctuary world"));return false;}
    TActorIterator<ALaginaSanctuary> It(World);auto* Sanctuary=It?*It:nullptr;
    if(!Sanctuary) {AddError(TEXT("Sanctuary missing"));return false;}
    TArray<UInstancedStaticMeshComponent*> Components;Sanctuary->GetComponents(Components);
    TMap<FString,TArray<FVector2D>> Runs;
    TSet<FString> Names;
    int Evidence=0,Altar=0;
    for(auto* Component:Components)
    {
        UStaticMesh* Mesh=Component->GetStaticMesh();if(!Mesh) continue;
        const FString Name=Mesh->GetName();
        if(Name.StartsWith(TEXT("SM_Frieze_Altar_"))) ++Altar;
        else if(Name.StartsWith(TEXT("SM_Frieze_"))) ++Evidence;
        if(!Name.StartsWith(TEXT("SM_FriezeRestored_"))) continue;
        TestFalse(TEXT("Restored scene is not repeated"),Names.Contains(Name));Names.Add(Name);
        TestEqual(TEXT("One instance of each restored scene"),Component->GetInstanceCount(),1);
        TestTrue(TEXT("Reliefs do not block walking"),Component->GetCollisionEnabled()==ECollisionEnabled::NoCollision);
        FTransform Transform;Component->GetInstanceTransform(0,Transform,true);
        const FBox Box=Mesh->GetBoundingBox().TransformBy(Transform);
        TestTrue(TEXT("Whole figure band remains 86 cm high"),FMath::Abs(Box.GetSize().Z-86)<1);
        for(const FString Side:{TEXT("East"),TEXT("North"),TEXT("West"),TEXT("South")})
            if(Name.Contains(TEXT("_")+Side+TEXT("_")))
            {
                const bool bLong=Side==TEXT("North") || Side==TEXT("South");
                Runs.FindOrAdd(Side).Add(FVector2D(bLong?Box.Min.X:Box.Min.Y,bLong?Box.Max.X:Box.Max.Y));
                if(Side==TEXT("East")) TestTrue(TEXT("East relief projects outward"),Box.Max.X>1240);
                if(Side==TEXT("West")) TestTrue(TEXT("West relief projects outward"),Box.Min.X< -1240);
                if(Side==TEXT("North")) TestTrue(TEXT("North relief projects outward"),Box.Min.Y< -895);
                if(Side==TEXT("South")) TestTrue(TEXT("South relief projects outward"),Box.Max.Y>895);
            }
    }
    const bool bEvidence=FParse::Param(FCommandLine::Get(),TEXT("LaginaFriezeEvidence"));
    TestEqual(TEXT("Altar photograph-derived panels retained"),Altar,2);
    TestEqual(TEXT("Surviving compositions available in evidence mode"),Evidence,bEvidence?24:0);
    TestEqual(TEXT("Complete distinct restoration sections"),Names.Num(),bEvidence?0:26);
    if(bEvidence) return true;
    TestEqual(TEXT("All four temple faces covered"),Runs.Num(),4);
    for(auto& Pair:Runs)
    {
        auto& Intervals=Pair.Value;Intervals.Sort([](auto A,auto B){return A.X<B.X;});
        const float Half=(Pair.Key==TEXT("North") || Pair.Key==TEXT("South"))?1233.5:889;
        TestTrue(Pair.Key+TEXT(" reaches first corner"),FMath::Abs(Intervals[0].X+Half)<1);
        TestTrue(Pair.Key+TEXT(" reaches last corner"),FMath::Abs(Intervals.Last().Y-Half)<1);
        for(int I=1;I<Intervals.Num();++I)
        {
            const float Joint=Intervals[I].X-Intervals[I-1].Y;
            TestTrue(Pair.Key+TEXT(" has narrow joints without missing lengths or overlapping panels"),Joint>=-.1 && Joint<1);
        }
    }
    return true;
}
#endif
