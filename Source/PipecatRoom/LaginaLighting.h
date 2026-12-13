// SPDX-License-Identifier: BSD-2-Clause
#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "LaginaLighting.generated.h"

class UDirectionalLightComponent;
class USkyLightComponent;
class UExponentialHeightFogComponent;
class UPostProcessComponent;
class UPointLightComponent;
class UStaticMeshComponent;
class UProceduralMeshComponent;
class UMaterialInstanceDynamic;

USTRUCT()
struct FLaginaTorch
{
    GENERATED_BODY()
    UPROPERTY() TObjectPtr<UPointLightComponent> Light;
    UPROPERTY() TObjectPtr<UProceduralMeshComponent> Flame;
    float Phase=0;
};

/** Runtime day/night lighting. Torch placements are interpretive scenery. */
UCLASS()
class ULaginaLighting : public UActorComponent
{
    GENERATED_BODY()
public:
    ULaginaLighting();
    void Initialize();
    void SetNight(bool bEnabled);
    bool IsNight() const { return bNight; }
    int32 TorchCount() const { return Torches.Num(); }
    virtual void TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* ThisTickFunction) override;
private:
    void AddTorch(FVector Feet,int32 Index);
    bool bNight=false;
    UPROPERTY() TObjectPtr<UDirectionalLightComponent> Sun;
    UPROPERTY() TObjectPtr<UDirectionalLightComponent> Moon;
    UPROPERTY() TObjectPtr<USkyLightComponent> Sky;
    UPROPERTY() TObjectPtr<UExponentialHeightFogComponent> Fog;
    UPROPERTY() TObjectPtr<UPostProcessComponent> Post;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> NightSky;
    UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Bronze;
    UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Wood;
    UPROPERTY() TArray<FLaginaTorch> Torches;
};
