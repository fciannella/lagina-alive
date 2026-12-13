// SPDX-License-Identifier: BSD-2-Clause
// Opt-in, reproducible eye-level material review; never adds a visitor HUD.
#include "LaginaSanctuary.h"
#include "Camera/PlayerCameraManager.h"
#include "Camera/CameraActor.h"
#include "LaginaGuideCharacter.h"
#include "LaginaTour.h"
#include "EngineUtils.h"
#include "DynamicResolutionState.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

void ALaginaSanctuary::ReviewVisuals(float DeltaSeconds)
{
    const bool bHero=FParse::Param(FCommandLine::Get(),TEXT("LaginaHeroReview"));
    if((!bHero && !FParse::Param(FCommandLine::Get(),TEXT("LaginaVisualReview"))) || !bCheckedNavigation || bVisualReviewCaptured) return;
    const double Now=GetWorld()->GetTimeSeconds();
    if(VisualReviewStart<0)
    {
        ShowDetail(13);
        if(bHero)
        {
            if(GetTour()) {GetTour()->Start();GetTour()->Pause();}
            TActorIterator<ALaginaGuideCharacter> It(GetWorld());
            if(It)
            {
                const FVector Aim=It->GetActorLocation()+FVector(0,0,30);
                const FVector Position=It->GetActorLocation()+It->GetActorForwardVector()*260+It->GetActorRightVector()*70+FVector(0,0,50);
                auto* Camera=GetWorld()->SpawnActor<ACameraActor>(Position,(Aim-Position).Rotation());
                if(Camera)
                {
                    UGameplayStatics::GetPlayerController(this,0)->SetViewTarget(Camera);
                    It->LookAt(Camera,120.f);
                }
            }
        }
        VisualReviewStart=Now;
        return;
    }
    // Allow temporal lighting and texture streaming to settle before sampling.
    if(Now-VisualReviewStart<10) return;
    VisualReviewFrameTimes.Add(DeltaSeconds*1000);
    if(Now-VisualReviewStart<25) return;
    bVisualReviewCaptured=true;
    VisualReviewFrameTimes.Sort();
    double Sum=0;
    for(float Frame:VisualReviewFrameTimes) Sum+=Frame;
    const int32 Count=VisualReviewFrameTimes.Num();
    auto* PC=UGameplayStatics::GetPlayerController(this,0);
    FVector Location=PC->PlayerCameraManager->GetCameraLocation();
    FVector2D ViewportSize=FVector2D::ZeroVector;
    if(GetWorld()->GetGameViewport()) GetWorld()->GetGameViewport()->GetViewportSize(ViewportSize);
    FDynamicResolutionStateInfos Resolution;
    GEngine->GetDynamicResolutionCurrentStateInfos(Resolution);
    const float Fraction=Resolution.ResolutionFractionApproximations[GDynamicPrimaryResolutionFraction];
    FString Report=FString::Printf(TEXT("Entrance visual review\nFrame samples: %d\nMean frame ms: %.2f\nMedian frame ms: %.2f\nP95 frame ms: %.2f\nAverage fps: %.1f\nCamera cm: %s\nOutput viewport: %.0f x %.0f\nApproximate dynamic render scale at capture: %.1f%%\n"),
        Count,Sum/Count,VisualReviewFrameTimes[Count/2],VisualReviewFrameTimes[FMath::Min(Count-1,FMath::FloorToInt(Count*.95))],1000*Count/Sum,*Location.ToString(),ViewportSize.X,ViewportSize.Y,Fraction*100);
    const FString Path=FPaths::ProjectSavedDir()/(bHero?TEXT("LaginaHeroReview"):TEXT("LaginaVisualReview"));
    FFileHelper::SaveStringToFile(Report,*(Path+TEXT(".txt")));
    FScreenshotRequest::RequestScreenshot(Path+TEXT(".png"),false,false);
    UE_LOG(LogTemp,Display,TEXT("LAGINA VISUAL REVIEW: %s"),*Report);
}
