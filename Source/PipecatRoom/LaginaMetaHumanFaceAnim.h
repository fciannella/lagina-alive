// SPDX-License-Identifier: BSD-2-Clause
#pragma once
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "AnimNodes/AnimNode_CopyPoseFromMesh.h"
#include "LaginaMetaHumanFaceAnim.generated.h"

/** Copies the guide's body pose, then supplies controls to MetaHuman RigLogic. */
struct FLaginaMetaHumanFaceProxy : public FAnimInstanceProxy
{
    explicit FLaginaMetaHumanFaceProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}
    virtual void Initialize(UAnimInstance* Instance) override;
    virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override;
    virtual void CacheBones() override;
    virtual void UpdateAnimationNode(const FAnimationUpdateContext& Context) override;
    virtual bool Evaluate(FPoseContext& Output) override;
private:
    FAnimNode_CopyPoseFromMesh CopyPose;
    float Blink=0, Jaw=0, Smile=0;
};

UCLASS(Transient, NotBlueprintable)
class ULaginaMetaHumanFaceAnim : public UAnimInstance
{
    GENERATED_BODY()
public:
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> BodySource;
    float Blink=0, Jaw=0, Smile=0;
protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
};
