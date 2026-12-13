// SPDX-License-Identifier: BSD-2-Clause
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GameFramework/HUD.h"
#include "LaginaSanctuary.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPipecatVoiceComponent;
class FJsonObject;
class ACharacter;
class UCameraComponent;
class ULaginaTour;
class ULaginaLighting;
class ULaginaCeremony;
class ULaginaEncounters;
class UInputAction;

struct FLaginaLandmark
{
    FString Id, Name;
    FVector Location, LookAt;
    TArray<FString> Aliases;
};

/** A reconstruction study built from Config/LaginaLayout.json; units in the file are metres. */
UCLASS()
class ALaginaSanctuary : public AActor
{
    GENERATED_BODY()
public:
    ALaginaSanctuary();
    virtual void Tick(float DeltaSeconds) override;
    FVector PlayerStart = FVector(5800, 5700, 100);
    float StartYaw = -110;
    TArray<FLaginaLandmark> Landmarks;
    TArray<FVector> ProcessionalWay;
    FString Status = TEXT("Explore the sanctuary. Press 1–9 or speak a destination.");
    FString Transcript;
    FString VoiceStatus = TEXT("Voice connecting");
    // Start with an unobstructed world; H can reveal the optional help overlay.
    bool bShowMap = false;
    bool bWalking = false;
    bool bOverview = false;
    void GoTo(const FString& Id,bool bRun=false);
    void StopWalking();
    void Command(const FString& Text);
    bool ApplyAvatarCommand(const TSharedPtr<FJsonObject>& Data);
    bool ApplyAvatarPlan(const TSharedPtr<FJsonObject>& Data);
    TSharedPtr<FJsonObject> AvatarState() const;
    TSharedPtr<FJsonObject> LastAvatarResult;
    void ShowDetail(int32 Index);
    void InitializePlayer(ACharacter* Player);
    void SetFirstPerson(bool bEnabled);
    void SetNightMode(bool bEnabled);
    bool IsNightMode() const;
    bool IsFirstPerson() const { return bFirstPerson; }
    bool IsVoiceWalking() const { return !VoiceMove.IsNearlyZero(); }
    bool IsPointerReleased() const { return bPointerReleased; }
    bool HasManualMovementInput() const;
    ULaginaTour* GetTour() const { return Tour; }
    ULaginaEncounters* GetEncounters() const { return Encounters; }
    ULaginaCeremony* GetCeremony() const { return Ceremony; }
    UFUNCTION() void OnTranscript(const FString& Text, bool bFinal);
    UFUNCTION() void OnVoiceReady();
    UFUNCTION() void OnVoiceError(const FString& Error);
protected:
    virtual void BeginPlay() override;
private:
    void BuildTemple(const TSharedPtr<FJsonObject>& Data);
    void BuildAltar(const TSharedPtr<FJsonObject>& Data);
    void BuildEntrance(const TSharedPtr<FJsonObject>& Data);
    void BuildSouthGateway(const TSharedPtr<FJsonObject>& Data);
    void BuildSouthGround();
    void BuildStoa(const TSharedPtr<FJsonObject>& Data);
    void StoneWall(FVector Center, FVector Size, float Yaw = 0, bool bDressed = false);
    void PavedWay(const TArray<FVector>& Points, float Width, bool bDressed = false);
    void Solid(const TArray<FVector>& Top, float Bottom, int32 Material, bool bCollide = true);
    void BuildLandscape();
    void BuildLighting();
    void BuildNavigation();
    void Column(FVector Base, float Height, float Radius, bool bCorinthian, bool bForceIonic=false, int32 Material=0);
    void BuildFriezes(float Floor, float ColumnHeight);
    void Box(FVector Center, FVector Size, int32 Material = 0, bool bCollide = true, FRotator Rotation = FRotator::ZeroRotator);
    void Shape(int32 Mesh, FVector Center, FVector Size, int32 Material, bool bCollide, FRotator Rotation = FRotator::ZeroRotator);
    bool Art(const FString& Name, FVector Center, FVector Scale = FVector::OneVector, FRotator Rotation = FRotator::ZeroRotator, int32 Material = 0);
    void Roof(FVector Center, float Length, float Width, float Rise, float Yaw = 0);
    void Pediment(FVector Center, float Width, float Rise, bool bReverse);
    void NavigationCheck();
    void ReviewVisuals(float DeltaSeconds);
    void SetOverview(bool bEnabled);
    void ApplyPerspective();
    void ReleasePointer();
    void ResumeMouseLook();
    void StartVoiceMove(FVector2D Direction,bool bRun=false,float DistanceM=0);
    void SetVoicePace(bool bRun);
    void RestoreVoicePace();
    void LoadExploration();
    const FLaginaLandmark* FindAvatarTarget(const FString& Id) const;
    void TickAvatarPlan();
    void SendAvatarState();
    void AvatarResult(const FString& State,const FString& Reason=TEXT(""));
    void CancelAvatarPlan(const FString& Reason=TEXT("cancelled"));
    void FinishVoiceMotion(bool bSuccess,const FString& Reason=TEXT(""));
    void TurnView(float Yaw, float Pitch, bool bLevel = false,bool bKeepMoving=false);
    TSharedPtr<FJsonObject> Layout;
    TSharedPtr<FJsonObject> Exploration;
    TArray<FLaginaLandmark> ExplorationTargets;
    TArray<TSharedPtr<FJsonObject>> AvatarPlan;
    FString AvatarRequest,AvatarWait;
    TSet<FString> AvatarSeenRequests;
    int32 AvatarStep=-1,AvatarEpoch=0,AvatarStateSeq=0;
    double AvatarNextState=0,AvatarStepStarted=0;
    bool bApplyingAvatarPlan=false;
    bool bAvatarWasManual=false,bAvatarWasMouse=false;
    UPROPERTY() TMap<FString, TObjectPtr<UInstancedStaticMeshComponent>> Batches;
    UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> Materials;
    UPROPERTY() TObjectPtr<UPipecatVoiceComponent> Voice;
    UPROPERTY() TObjectPtr<ULaginaTour> Tour;
    UPROPERTY() TObjectPtr<ULaginaLighting> Lighting;
    UPROPERTY() TObjectPtr<ULaginaCeremony> Ceremony;
    UPROPERTY() TObjectPtr<ULaginaEncounters> Encounters;
    UPROPERTY() TObjectPtr<AActor> OverviewCamera;
    UPROPERTY() TObjectPtr<AActor> DetailCamera;
    UPROPERTY() TObjectPtr<ACharacter> Avatar;
    UPROPERTY() TObjectPtr<UCameraComponent> FirstPersonCamera;
    UPROPERTY() TObjectPtr<UCameraComponent> ThirdPersonCamera;
    UPROPERTY() TObjectPtr<UInputAction> MovementAction;
    bool bFirstPerson = true;
    bool bPointerReleased = false;
    bool bOriginalControllerYaw = false;
    bool bOriginalOrientToMovement = true;
    bool bOriginalOwnerNoSee = false;
    bool bOriginalCastHiddenShadow = false;
    FVector2D VoiceMove = FVector2D::ZeroVector;
    FVector2D VoiceTurnRate = FVector2D::ZeroVector;
    FVector VoiceLastLocation = FVector::ZeroVector;
    float VoiceDistanceRemaining=-1,VoiceTravelSpeed=220,VoiceSavedWalkSpeed=220;
    bool bVoiceSpeedOverride=false;
    bool bTurningView = false;
    FRotator TurnTarget = FRotator::ZeroRotator;
    int32 DetailView = -1;
    TArray<FVector> Route;
    int32 RouteAt = 0;
    FString Destination;
    double LastProgressTime = 0;
    FVector LastProgressLocation = FVector::ZeroVector;
    bool bCheckedNavigation = false;
    double BeginTime = 0;
    double VisualReviewStart = -1;
    bool bVisualReviewCaptured = false;
    TArray<float> VisualReviewFrameTimes;
};

UCLASS()
class ALaginaHUD : public AHUD
{
    GENERATED_BODY()
public:
    virtual void DrawHUD() override;
};
