// SPDX-License-Identifier: BSD-2-Clause
#pragma once
#include "CoreMinimal.h"
#include "RoomCharacter.h"
#include "LaginaGuideCharacter.generated.h"

class UChildActorComponent;
class USkeletalMeshComponent;

/** Thaleia's human appearance, using the existing locomotion and gesture rig. */
UCLASS()
class ALaginaGuideCharacter : public ARoomCharacter
{
    GENERATED_BODY()
public:
    ALaginaGuideCharacter();
    virtual void Tick(float DeltaSeconds) override;
    void SetPerformance(float VoiceLevel, bool bSpeaking, bool bListening);
    bool HasHumanAppearance() const { return bHumanAppearance; }
    bool HasMetaHumanAppearance() const { return bMetaHumanAppearance; }
    USkeletalMeshComponent* GetFaceMesh() const { return Face; }
    bool bCeremonialAppearance=false;
protected:
    virtual void BeginPlay() override;
private:
    bool SetupMetaHuman();
    UPROPERTY() TObjectPtr<UChildActorComponent> MetaHuman;
    UPROPERTY() TObjectPtr<USkeletalMeshComponent> Costume;
    UPROPERTY() TObjectPtr<USkeletalMeshComponent> Face;
    bool bMetaHumanAppearance=false;
    bool bHumanAppearance=false, bTalking=false, bAttentive=false;
    float SpeechLevel=0, Jaw=0, Smile=0, BlinkTime=-1, BlinkIn=2.8f;
};
