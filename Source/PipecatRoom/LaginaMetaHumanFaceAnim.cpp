// SPDX-License-Identifier: BSD-2-Clause
#include "LaginaMetaHumanFaceAnim.h"
#include "Components/SkeletalMeshComponent.h"

void FLaginaMetaHumanFaceProxy::Initialize(UAnimInstance* Instance)
{
    FAnimInstanceProxy::Initialize(Instance);
    CopyPose.bUseAttachedParent=true;
    CopyPose.bCopyCurves=true;
    CopyPose.Initialize_AnyThread(FAnimationInitializeContext(this));
}

void FLaginaMetaHumanFaceProxy::PreUpdate(UAnimInstance* Instance,float DeltaSeconds)
{
    FAnimInstanceProxy::PreUpdate(Instance,DeltaSeconds);
    const auto* Face=CastChecked<ULaginaMetaHumanFaceAnim>(Instance);
    CopyPose.SourceMeshComponent=Face->BodySource;
    CopyPose.PreUpdate(Instance);
    Blink=Face->Blink;Jaw=Face->Jaw;Smile=Face->Smile;
}

void FLaginaMetaHumanFaceProxy::CacheBones()
{
    if(bBoneCachesInvalidated)
    {
        CopyPose.CacheBones_AnyThread(FAnimationCacheBonesContext(this));
        bBoneCachesInvalidated=false;
    }
}

void FLaginaMetaHumanFaceProxy::UpdateAnimationNode(const FAnimationUpdateContext& Context)
{
    UpdateCounter.Increment();
    CopyPose.Update_AnyThread(Context);
}

bool FLaginaMetaHumanFaceProxy::Evaluate(FPoseContext& Output)
{
    CopyPose.Evaluate_AnyThread(Output);
    Output.Curve.Set(TEXT("CTRL_expressions_eyeBlinkL"),Blink);
    Output.Curve.Set(TEXT("CTRL_expressions_eyeBlinkR"),Blink);
    Output.Curve.Set(TEXT("CTRL_expressions_jawOpen"),Jaw);
    Output.Curve.Set(TEXT("CTRL_expressions_mouthCornerPullL"),Smile);
    Output.Curve.Set(TEXT("CTRL_expressions_mouthCornerPullR"),Smile);
    return true;
}

FAnimInstanceProxy* ULaginaMetaHumanFaceAnim::CreateAnimInstanceProxy()
{
    return new FLaginaMetaHumanFaceProxy(this);
}
