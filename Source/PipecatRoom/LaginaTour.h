// SPDX-License-Identifier: BSD-2-Clause
#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "LaginaTour.generated.h"

class ALaginaSanctuary;
class ARoomCharacter;
class UPipecatVoiceComponent;

/** Unreal owns position and tour progress; the voice service describes acknowledged events. */
UCLASS()
class ULaginaTour : public UActorComponent
{
    GENERATED_BODY()
public:
    ULaginaTour();
    void Initialize(ALaginaSanctuary* InWorld, UPipecatVoiceComponent* InVoice);
    virtual void TickComponent(float Delta, ELevelTick Type, FActorComponentTickFunction* Fn) override;
    bool Handle(const FString& Text);
    void Start();
    void Visit(const FString& Id);
    void Next();
    void Skip();
    void Pause();
    void Resume();
    void End();
    void Follow(bool bEnabled);
    void Sync(const FString& Event = TEXT("sync"));
    bool IsActive() const { return bActive; }
    bool IsPaused() const { return bPaused; }
    bool IsFollowing() const { return bFollow; }
    bool HasArrived() const { return bArrived; }
    bool HasExplainedStop() const { return bStopExplained; }
    int32 GetLeg() const { return Leg; }
    bool RoutesVoice() const { return bVoiceRouter; }
    FString GetStop() const { return StopId; }
    ARoomCharacter* GetGuide() const { return Guide; }
    UFUNCTION() void ServerMessage(const FString& Json);
    UFUNCTION() void Speaking();
    UFUNCTION() void Silent();
    UFUNCTION() void Interrupted();
    UFUNCTION() void UserSpeaking();
    UFUNCTION() void UserStoppedSpeaking();
    UFUNCTION() void Disconnected();
private:
    bool SpawnGuide();
    bool PathTo(const FVector& From, const FVector& To, TArray<FVector>& Out) const;
    UPROPERTY() TObjectPtr<ALaginaSanctuary> Sanctuary;
    UPROPERTY() TObjectPtr<UPipecatVoiceComponent> Voice;
    UPROPERTY() TObjectPtr<ARoomCharacter> Guide;
    TMap<FString,FString> Commands;
    TArray<FString> Stops;
    TArray<FVector> GuidePath, FollowPath;
    int32 GuidePoint=1, FollowPoint=1, Session=0, Leg=0, EventSequence=0;
    FString StopId;
    bool bActive=false, bPaused=false, bFollow=false, bArrived=false;
    bool bSpeaking=false, bVoiceRouter=false, bWaiting=false, bListening=false;
    bool bStopExplained=false, bNarrationPending=false, bNarrationPlaying=false;
    double NextFollowPlan=0, NextSync=0, LastGuideProgress=0, LastFollowProgress=0;
    FVector GuideProgress, FollowProgress;
    float ManualWalkSpeed=220.f, FollowSpeed=0.f;
};
