// SPDX-License-Identifier: BSD-2-Clause
#include "LaginaLighting.h"
#include "RoomShapes.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ProceduralMeshComponent.h"

ULaginaLighting::ULaginaLighting()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.TickInterval=.05f;
}

void ULaginaLighting::Initialize()
{
    auto* Owner=GetOwner();auto* Root=Owner->GetRootComponent();
    auto* Atmosphere=NewObject<USkyAtmosphereComponent>(Owner,TEXT("LaginaAtmosphere"));
    Atmosphere->SetupAttachment(Root);Atmosphere->RegisterComponent();
    Sun=NewObject<UDirectionalLightComponent>(Owner,TEXT("LaginaSun"));
    Sun->SetupAttachment(Root);Sun->SetMobility(EComponentMobility::Movable);
    Sun->SetRelativeRotation(FRotator(-38,145,0));Sun->SetLightColor(FLinearColor::MakeFromColorTemperature(5800));
    Sun->SetAtmosphereSunLight(true);Sun->SetLightSourceAngle(.65);Sun->RegisterComponent();
    Moon=NewObject<UDirectionalLightComponent>(Owner,TEXT("LaginaMoon"));
    Moon->SetupAttachment(Root);Moon->SetMobility(EComponentMobility::Movable);
    Moon->SetRelativeRotation(FRotator(-32,35,0));Moon->SetLightColor(FLinearColor(.74,.83,1));
    // The sky material draws the moon at precisely the opposite of its light rays.
    Moon->SetAtmosphereSunLight(false);Moon->SetLightSourceAngle(.65);Moon->SetIntensity(.65);Moon->RegisterComponent();
    Sky=NewObject<USkyLightComponent>(Owner,TEXT("LaginaSkyLight"));
    Sky->SetupAttachment(Root);Sky->SetMobility(EComponentMobility::Movable);
    Sky->bRealTimeCapture=true;Sky->RegisterComponent();
    Fog=NewObject<UExponentialHeightFogComponent>(Owner,TEXT("LaginaFog"));
    Fog->SetupAttachment(Root);Fog->SetFogHeightFalloff(.2);Fog->RegisterComponent();
    Post=NewObject<UPostProcessComponent>(Owner,TEXT("LaginaExposure"));Post->SetupAttachment(Root);Post->bUnbound=true;
    auto& P=Post->Settings;
    P.bOverride_AutoExposureMinBrightness=true;P.bOverride_AutoExposureMaxBrightness=true;
    P.bOverride_AutoExposureBias=true;P.AutoExposureBias=.35;
    P.bOverride_AutoExposureSpeedUp=true;P.AutoExposureSpeedUp=3;
    P.bOverride_AutoExposureSpeedDown=true;P.AutoExposureSpeedDown=3;
    P.bOverride_LocalExposureHighlightContrastScale=true;P.LocalExposureHighlightContrastScale=.8;
    P.bOverride_LocalExposureShadowContrastScale=true;P.LocalExposureShadowContrastScale=.65;
    P.bOverride_BloomIntensity=true;
    P.bOverride_VignetteIntensity=true;P.VignetteIntensity=.08;
    P.bOverride_MotionBlurAmount=true;P.MotionBlurAmount=0;Post->RegisterComponent();

    NightSky=NewObject<UStaticMeshComponent>(Owner,TEXT("LaginaNightSky"));NightSky->SetupAttachment(Root);
    NightSky->SetStaticMesh(RoomShapes::Mesh(RoomShapes::EShape::Sphere));NightSky->SetRelativeScale3D(FVector(20000));
    NightSky->SetCollisionEnabled(ECollisionEnabled::NoCollision);NightSky->SetCanEverAffectNavigation(false);
    NightSky->SetCastShadow(false);
    if(auto* Parent=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Lagina/Lighting/M_NightSky.M_NightSky")))
    {
        auto* Material=UMaterialInstanceDynamic::Create(Parent,this);
        Material->SetVectorParameterValue(TEXT("MoonDirection"),FLinearColor(-Moon->GetForwardVector()));
        NightSky->SetMaterial(0,Material);
    }
    NightSky->RegisterComponent();
    Bronze=RoomShapes::Material(this,FLinearColor(.085,.045,.018),.34);
    Bronze->SetScalarParameterValue(TEXT("Metallic"),.78);
    Wood=RoomShapes::Material(this,FLinearColor(.055,.025,.009),.92);
    // Raised floors and positions follow the built layout. Leave doors, stairs,
    // processional paths and the altar table clear; these are not excavated finds.
    const FVector Locations[]={
        {53.7,48.8,2.75},{61.3,48.8,2.75},{53.7,39.8,2.75},{61.3,39.8,2.75},
        {53.5,32,0},{61.5,32,0},{40,23,0},{28,12,0},
        {11.8,-4.5,1.5},{11.8,4.5,1.5},{5.6,-2.6,1.5},{5.6,2.6,1.5},
        {-5.8,-2.7,1.5},{-5.8,2.7,1.5},
        {38.0,-3.2,0},{35.5,-12.0,0},{44.3,-3.9,1.8},{41.8,-13.2,1.8},
        {-54,-18,.3},{-54,20,.3},{-25,-59,.3},{25,-59,.3},{67,-59,.3},
        {87,-30,.3},{87,7,.3},{19.4,46,2.75},{-21.9,53.6,2.75}};
    for(int32 I=0;I<UE_ARRAY_COUNT(Locations);++I)AddTorch(Locations[I]*100,I);
    SetNight(FParse::Param(FCommandLine::Get(),TEXT("LaginaNight")));
}

void ULaginaLighting::AddTorch(FVector Feet,int32 Index)
{
    auto* Owner=GetOwner();auto* Root=Owner->GetRootComponent();
    auto Part=[&](RoomShapes::EShape Shape,FVector At,FVector Size,UMaterialInstanceDynamic* Mat,FRotator Rotation=FRotator::ZeroRotator)
    {
        auto* C=RoomShapes::Add(Owner,Root,Shape,Feet+At,Size,FLinearColor::White,.5,Rotation);
        C->SetMaterial(0,Mat);C->SetCanEverAffectNavigation(false);return C;
    };
    // Slender bronze tripod with a bound, charred wooden torch in its cup.
    Part(RoomShapes::EShape::Cylinder,{0,0,91},{5.5,5.5,160},Bronze);
    for(int32 I=0;I<3;++I)
    {
        const float A=I*2*PI/3;const FVector Foot(24*FMath::Cos(A),24*FMath::Sin(A),3),Top(0,0,51);
        const FVector Delta=Top-Foot;
        Part(RoomShapes::EShape::Cylinder,(Top+Foot)/2,FVector(3,3,Delta.Size()),Bronze,FRotationMatrix::MakeFromZ(Delta).Rotator());
        Part(RoomShapes::EShape::Sphere,Foot,{10,6,4},Bronze,FRotator(0,FMath::RadiansToDegrees(A),0));
    }
    for(float H:{56.f,146.f,167.f})Part(RoomShapes::EShape::Sphere,{0,0,H},{11,11,5},Bronze);
    Part(RoomShapes::EShape::Cone,{0,0,174},{15,15,14},Bronze,FRotator(180,0,0));
    Part(RoomShapes::EShape::Cylinder,{0,0,188},{8,8,35},Wood);
    for(float H:{180.f,187.f,194.f})Part(RoomShapes::EShape::Cylinder,{0,0,H},{10,10,2},Bronze);

    FLaginaTorch T;T.Phase=Index*2.39996f;
    T.Flame=NewObject<UProceduralMeshComponent>(Owner);T.Flame->SetupAttachment(Root);
    T.Flame->SetMobility(EComponentMobility::Movable);T.Flame->SetRelativeLocation(Feet+FVector(0,0,195));
    T.Flame->SetCollisionEnabled(ECollisionEnabled::NoCollision);T.Flame->SetCanEverAffectNavigation(false);T.Flame->SetCastShadow(false);
    // One vertical billboard: no intersecting opaque cones or expensive particles.
    const TArray<FVector> V={{0,-22,0},{0,22,0},{0,22,65},{0,-22,65}};
    const TArray<int32> Tri={0,1,2,0,2,3};const TArray<FVector2D> UV={{0,1},{1,1},{1,0},{0,0}};
    T.Flame->CreateMeshSection_LinearColor(0,V,Tri,{},UV,{}, {},false);
    if(auto* Parent=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Lagina/Lighting/M_TorchFlame.M_TorchFlame")))
    {
        auto* Mat=UMaterialInstanceDynamic::Create(Parent,this);Mat->SetScalarParameterValue(TEXT("Seed"),T.Phase);
        T.Flame->SetMaterial(0,Mat);
    }
    T.Flame->RegisterComponent();
    T.Light=NewObject<UPointLightComponent>(Owner);T.Light->SetupAttachment(Root);T.Light->SetMobility(EComponentMobility::Movable);
    T.Light->SetRelativeLocation(Feet+FVector(0,0,216));T.Light->SetIntensityUnits(ELightUnits::Lumens);
    T.Light->SetIntensity(650);T.Light->SetLightColor(FLinearColor(1,.62,.36));
    T.Light->SetAttenuationRadius(1000);T.Light->SetSourceRadius(8);T.Light->SetSoftSourceRadius(14);
    T.Light->SetIndirectLightingIntensity(.5);T.Light->SetCastShadows(true);
    T.Light->MaxDrawDistance=2800;T.Light->MaxDistanceFadeRange=600;T.Light->RegisterComponent();
    Torches.Add(T);
}

void ULaginaLighting::SetNight(bool bEnabled)
{
    bNight=bEnabled;
    if(!Sun || !Post)return;
    Sun->SetIntensity(bNight?0:65000);Sun->SetVisibility(!bNight);
    Moon->SetVisibility(bNight);NightSky->SetVisibility(bNight);
    Sky->SetIntensity(bNight?1.0:1.4);
    Fog->SetFogDensity(bNight?.0005:.001);
    Fog->SetFogInscatteringColor(bNight?FLinearColor(.008,.014,.025):FLinearColor(.447,.638,1));
    auto& P=Post->Settings;
    P.AutoExposureMinBrightness=bNight?0.0:12.5;
    // A moving group can bring several flames into the same close view.
    // Let exposure adapt enough to preserve skin and white-marble highlights.
    P.AutoExposureMaxBrightness=bNight?5.0:14.0;
    P.BloomIntensity=bNight?.3:.08;
    for(auto& T:Torches){T.Light->SetVisibility(bNight);T.Flame->SetVisibility(bNight);}
    Sky->RecaptureSky();SetComponentTickEnabled(bNight);
    UE_LOG(LogTemp,Display,TEXT("Lagina lighting: %s (%d torches)"),bNight?TEXT("night"):TEXT("day"),Torches.Num());
}

void ULaginaLighting::TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* TickFunction)
{
    Super::TickComponent(DeltaTime,TickType,TickFunction);
    if(!bNight)return;
    const float Time=GetWorld()->GetTimeSeconds();
    auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0);
    const FVector Eye=Camera?Camera->GetCameraLocation():FVector::ZeroVector;
    for(auto& T:Torches)
    {
        const float Distance=FVector::DistSquared(Eye,T.Light->GetComponentLocation());
        if(Distance>FMath::Square(3000.f))continue;
        const float Flicker=1+.065f*FMath::Sin(Time*8.3f+T.Phase)+.035f*FMath::Sin(Time*17.7f+T.Phase*2);
        T.Light->SetIntensity(650*Flicker);
        // Keep occlusion on every torch so light cannot pass through temple walls.
        // MaxDrawDistance and its fade bound the shadow cost; animate only nearby flames.
        T.Flame->SetWorldRotation(FRotator(0,(Eye-T.Flame->GetComponentLocation()).Rotation().Yaw,0));
    }
}
