// SPDX-License-Identifier: BSD-2-Clause
#pragma once
#include "CoreMinimal.h"
#include "RoomCharacter.h"
#include "LaginaPopulation.generated.h"

class USkeletalMeshComponent;
class UAnimSequence;
class FJsonObject;

/** Inhabitants pause their local routine during an individual conversation. */
UCLASS()
class ALaginaVisitor : public ARoomCharacter
{
    GENERATED_BODY()
public:
    FString Appearance;
    FLinearColor Cloth = FLinearColor(.55,.43,.27), Trim = FLinearColor(.13,.10,.06);
    TArray<FVector> Stops;
    float WalkSpeed=105, PauseSeconds=8;
    FVector InitialLocation;
    int32 CompletedWalks=0;
    void SetCompanion(AActor* Other);
    void SetConversation(AActor* Visitor);
    bool IsConversing() const { return ConversationPartner.IsValid(); }
    void SetConversationVoice(float Level, bool bSpeaking);
    virtual void Tick(float Dt) override;
    bool HasAppearance() const { return bAppearance; }
    bool bProcessionControlled=false;
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
    TArray<FVector> Path;
    int32 StopIndex=0, PathIndex=0;
    float Pause=0, GestureIn=3, BlinkIn=3, BlinkTime=-1, Stuck=0;
    bool bAppearance=false;
    FRandomStream Random;
    UPROPERTY() TObjectPtr<AActor> Focus;
    TWeakObjectPtr<AActor> Companion, ConversationPartner;
    float ConversationLevel=0, Jaw=0;
    bool bConversationSpeaking=false;
};

UCLASS()
class ALaginaGoat : public AActor
{
    GENERATED_BODY()
public:
    ALaginaGoat();
    TArray<FVector> Stops;
    FLinearColor Coat = FLinearColor(.48,.40,.27);
    float Phase=0, Size=1;
    int32 CompletedWalks=0;
    virtual void Tick(float Dt) override;
    USkeletalMeshComponent* GetBody() const { return Body; }
protected:
    virtual void BeginPlay() override;
private:
    UPROPERTY() TObjectPtr<USkeletalMeshComponent> Body;
    UPROPERTY() TObjectPtr<UAnimSequence> Browse;
    UPROPERTY() TObjectPtr<UAnimSequence> Walk;
    TArray<FVector> Path;
    int32 StopIndex=0, PathIndex=0;
    float Pause=5;
    bool bWalking=false;
    FRandomStream Random;
};

/** One lightweight owner for authored, navmesh-checked sanctuary life. */
UCLASS()
class ALaginaPopulation : public AActor
{
    GENERATED_BODY()
public:
    ALaginaPopulation();
    virtual void Tick(float Dt) override;
    const TArray<TObjectPtr<ALaginaVisitor>>& GetPeople() const { return People; }
    const TArray<TObjectPtr<ALaginaGoat>>& GetAnimals() const { return Animals; }
    bool IsReady() const { return bReady; }
protected:
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
private:
    void Populate();
    bool bReady=false;
    UPROPERTY() TArray<TObjectPtr<ALaginaVisitor>> People;
    UPROPERTY() TArray<TObjectPtr<ALaginaGoat>> Animals;
    UPROPERTY() TArray<TObjectPtr<AActor>> Props;
};
