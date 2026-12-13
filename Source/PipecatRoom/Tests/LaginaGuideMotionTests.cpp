// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaSanctuary.h"
#include "../LaginaTour.h"
#include "../LaginaGuideCharacter.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Camera/CameraActor.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/GameViewportClient.h"
#include "Misc/Paths.h"

class FLaginaGuideMotion final : public IAutomationLatentCommand
{
public:
    explicit FLaginaGuideMotion(FAutomationTestBase* InTest):Test(InTest) {}
    bool Update() override
    {
        UWorld* World=nullptr;
        for(const FWorldContext& C:GEngine->GetWorldContexts())
            if(C.WorldType==EWorldType::Game || C.WorldType==EWorldType::PIE) {World=C.World();break;}
        if(!World || World->GetTimeSeconds()<10)
        {
            if(FPlatformTime::Seconds()-Requested>75) {Test->AddError(TEXT("No ready game world"));return true;}
            return false;
        }
        TActorIterator<ALaginaSanctuary> It(World);
        if(!It || !It->GetTour()) {Test->AddError(TEXT("No sanctuary tour"));return true;}
        auto* Tour=It->GetTour();
        const double Now=World->GetTimeSeconds();
        if(Start<0)
        {
            OriginalWalkSpeed=UGameplayStatics::GetPlayerCharacter(World,0)->GetCharacterMovement()->MaxWalkSpeed;
            It->ShowDetail(13);Tour->Start();Tour->Visit(TEXT("altar"));
            Guide=Cast<ALaginaGuideCharacter>(Tour->GetGuide());
            if(!Guide.IsValid() || !Guide->HasMetaHumanAppearance()) {Test->AddError(TEXT("MetaHuman guide unavailable"));return true;}
            Camera=World->SpawnActor<ACameraActor>();
            UGameplayStatics::GetPlayerController(World,0)->SetViewTarget(Camera.Get());
            auto* Driver=Guide->GetMesh();
            TArray<USkeletalMeshComponent*> Parts;Guide->GetComponents(Parts);
            auto* DriverMesh=Driver->GetSkeletalMeshAsset();
            Test->AddInfo(FString::Printf(TEXT("Driver %s, bones %d, postprocess %s, update-rate optimization %d"),
                *DriverMesh->GetName(),DriverMesh->GetRefSkeleton().GetNum(),*GetNameSafe(Driver->GetPostProcessInstance()),Driver->bEnableUpdateRateOptimizations));
            for(auto* Part:Parts) if(Part->GetFName()==TEXT("AncientClothing"))
            {
                auto* Mesh=Part->GetSkeletalMeshAsset();
                TArray<FTransform> DriverRef,ClothRef;
                auto Fill=[](const FReferenceSkeleton& Ref,TArray<FTransform>& Out)
                {
                    Out=Ref.GetRefBonePose();
                    for(int32 I=0;I<Out.Num();++I) if(Ref.GetParentIndex(I)>=0) Out[I]=Out[I]*Out[Ref.GetParentIndex(I)];
                };
                Fill(DriverMesh->GetRefSkeleton(),DriverRef);Fill(Mesh->GetRefSkeleton(),ClothRef);
                float MaxMismatch=0;FName Worst;
                for(const auto& Section:Mesh->GetResourceForRendering()->LODRenderData[0].RenderSections)
                    for(const auto Bone:Section.BoneMap)
                    {
                        const FName Name=Mesh->GetRefSkeleton().GetBoneName(Bone);
                        const int32 Index=DriverMesh->GetRefSkeleton().FindBoneIndex(Name);
                        if(Index==INDEX_NONE) {Test->AddError(TEXT("Costume bone missing in driver: ")+Name.ToString());continue;}
                        const float D=FVector::Dist(ClothRef[Bone].GetLocation(),DriverRef[Index].GetLocation());
                        if(D>MaxMismatch) {MaxMismatch=D;Worst=Name;}
                    }
                Test->AddInfo(FString::Printf(TEXT("Costume bind-pose maximum offset %.3f cm at %s"),MaxMismatch,*Worst.ToString()));
            }
            Start=Now;return false;
        }
        if(!Guide.IsValid()) {Test->AddError(TEXT("Guide vanished"));return true;}
        const FVector P=Guide->GetActorLocation();
        const FVector CameraPosition=P+FVector(-240,160,45);
        Camera->SetActorLocationAndRotation(CameraPosition,(P+FVector(0,0,25)-CameraPosition).Rotation());
        if(Now-Start>3)
        {
            auto* Body=Guide->GetMesh();auto* Face=Guide->GetFaceMesh();
            const FVector Root=Body->GetSocketTransform(TEXT("root"),RTS_Component).GetLocation();
            MaxRootDrift=FMath::Max(MaxRootDrift,Root.Size2D());
            if(bHaveRoot) MaxRootStep=FMath::Max(MaxRootStep,FVector::Dist2D(Root,PreviousRoot));
            PreviousRoot=Root;bHaveRoot=true;
            const FVector Pelvis=Body->GetSocketTransform(TEXT("pelvis"),RTS_Component).GetLocation();
            MaxPelvisDrift=FMath::Max(MaxPelvisDrift,Pelvis.Size2D());
            if(bHavePelvis) MaxPelvisStep=FMath::Max(MaxPelvisStep,FVector::Dist2D(Pelvis,PreviousPelvis));
            PreviousPelvis=Pelvis;bHavePelvis=true;
            const float Gap=FVector::Dist(Body->GetSocketLocation(TEXT("head")),Face->GetSocketLocation(TEXT("head")));
            MaxFaceGap=FMath::Max(MaxFaceGap,Gap);
            FrameTimes.Add(World->GetDeltaSeconds()*1000);
            if(Now-Start>14 && Guide->GetVelocity().Size2D()>150)
            {
                const double Error=UGameplayStatics::GetPlayerPawn(World,0)->GetVelocity().Size2D()-Guide->GetVelocity().Size2D();
                SpeedError+=Error;SpeedErrorSquared+=Error*Error;++SpeedSamples;
            }
            if(Now-Start>NextShot)
            {
                FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir()/FString::Printf(TEXT("ThaleiaMotion-%d.png"),Shot++),false,false);
                NextShot+=5;
            }
        }
        if(Now-Start<28) return false;
        FrameTimes.Sort();double Sum=0;for(float Ms:FrameTimes)Sum+=Ms;
        Test->AddInfo(FString::Printf(TEXT("Walking: %d frames, mean %.2f ms, P95 %.2f ms, face/head maximum separation %.3f cm"),
            FrameTimes.Num(),Sum/FrameTimes.Num(),FrameTimes[FMath::FloorToInt(FrameTimes.Num()*.95)],MaxFaceGap));
        Test->TestTrue(TEXT("Face stays attached to the moving body"),MaxFaceGap<1.f);
        Test->AddInfo(FString::Printf(TEXT("Locomotion root: maximum drift %.2f cm; largest frame step %.2f cm"),MaxRootDrift,MaxRootStep));
        Test->TestTrue(TEXT("In-place walking stays centered on the movement capsule"),MaxRootDrift<5);
        Test->AddInfo(FString::Printf(TEXT("Locomotion pelvis: maximum planar offset %.2f cm; largest frame step %.2f cm"),MaxPelvisDrift,MaxPelvisStep));
        Test->TestTrue(TEXT("Hip motion does not duplicate navigation travel"),MaxPelvisDrift<15);
        Test->TestTrue(TEXT("Walking loops do not snap the hips backwards"),MaxPelvisStep<8);
        const double SpeedDeviation=SpeedSamples?FMath::Sqrt(FMath::Max(0.,SpeedErrorSquared/SpeedSamples-FMath::Square(SpeedError/SpeedSamples))):0;
        Test->AddInfo(FString::Printf(TEXT("Follow motion: %d steady-walk samples, relative-speed standard deviation %.2f cm/s"),SpeedSamples,SpeedDeviation));
        Test->TestTrue(TEXT("Sufficient steady walking sampled"),SpeedSamples>120);
        Test->TestTrue(TEXT("Visitor follows at a steady walking speed instead of braking in pulses"),SpeedDeviation<20);
        Tour->End();UGameplayStatics::GetPlayerController(World,0)->SetViewTarget(UGameplayStatics::GetPlayerPawn(World,0));
        Test->TestEqual(TEXT("Ending follow restores manual walking speed"),UGameplayStatics::GetPlayerCharacter(World,0)->GetCharacterMovement()->MaxWalkSpeed,OriginalWalkSpeed);
        Camera->Destroy();return true;
    }
private:
    FAutomationTestBase* Test;
    TWeakObjectPtr<ALaginaGuideCharacter> Guide;
    TWeakObjectPtr<ACameraActor> Camera;
    double Start=-1,NextShot=5;
    int32 Shot=0;float MaxFaceGap=0;
    TArray<float> FrameTimes;
    int32 SpeedSamples=0;double SpeedError=0,SpeedErrorSquared=0;
    double Requested=FPlatformTime::Seconds();float OriginalWalkSpeed=0;
    FVector PreviousRoot;bool bHaveRoot=false;float MaxRootDrift=0,MaxRootStep=0;
    FVector PreviousPelvis;bool bHavePelvis=false;float MaxPelvisDrift=0,MaxPelvisStep=0;
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaGuideMotionTest,"Lagina.Tour.MotionContinuity",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaGuideMotionTest::RunTest(const FString&)
{
    if (!FPackageName::DoesPackageExist(TEXT("/Game/MetaHumans/Thaleia/BP_Thaleia")))
    {
        AddInfo(TEXT("Install the optional MetaHuman art to run the guide motion check."));
        return true;
    }
    FAutomationTestFramework::Get().EnqueueLatentCommand(MakeShared<FLaginaGuideMotion>(this));return true;
}
#endif
