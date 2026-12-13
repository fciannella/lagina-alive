// SPDX-License-Identifier: BSD-2-Clause
#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "GameFramework/Actor.h"
#include "LaginaCeremony.generated.h"

class ARoomCharacter;
class USceneComponent;
class UPointLightComponent;
class UProceduralMeshComponent;
class FJsonObject;

/** A carried object follows the evaluated hand, never the invisible body mesh's visibility. */
UCLASS()
class ALaginaCeremonialProp : public AActor
{
    GENERATED_BODY()
public:
    ALaginaCeremonialProp();
    void Initialize(ARoomCharacter* Person,bool bTorch,int32 Seed);
    virtual void Tick(float Dt) override;
private:
    TWeakObjectPtr<ARoomCharacter> Bearer;
    UPROPERTY() TObjectPtr<USceneComponent> PropRoot;
    UPROPERTY() TObjectPtr<UPointLightComponent> Light;
    UPROPERTY() TObjectPtr<UProceduralMeshComponent> Flame;
    float Phase=0;
};

struct FLaginaProcessionMember
{
    TWeakObjectPtr<ARoomCharacter> Person;
    TArray<FVector> Path;
    int32 Next=1;
    float Delay=0,Blocked=0;
    bool bArrived=false;
};

/** Interpretive sanctuary arrival plus persistent, visitor-placed fruit. */
UCLASS()
class ULaginaCeremony : public UActorComponent
{
    GENERATED_BODY()
public:
    ULaginaCeremony();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float Dt,ELevelTick Tick,FActorComponentTickFunction* Fn) override;
    bool Procession(const FString& Mode);
    bool PlaceFruit(const FString& Where,int32 Count);
    bool UndoFruit();
    TSharedPtr<FJsonObject> State() const;
    FString GetPhase() const { return Phase; }
    int32 FruitCount() const { return Fruit.Num(); }
    const TArray<FLaginaProcessionMember>& GetMembers() const { return Members; }
    // Native tests use a separate save file; the visitor's arrangement is untouched.
    FString SaveFile;
    bool LoadFruit();
private:
    bool Start();
    void ClearProcession();
    AActor* SpawnFruit(const FTransform& Transform,int32 Batch);
    bool SaveFruit() const;
    FString Phase=TEXT("idle");
    TArray<FLaginaProcessionMember> Members;
    UPROPERTY() TArray<TObjectPtr<AActor>> CeremonyActors;
    UPROPERTY() TArray<TObjectPtr<AActor>> Fruit;
    TArray<int32> FruitBatches;
    int32 NextBatch=0;
    bool bAutoStart=false;
    double RetryAt=0;
};
