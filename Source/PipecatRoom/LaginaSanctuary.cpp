// SPDX-License-Identifier: BSD-2-Clause
#include "LaginaSanctuary.h"
#include "LaginaCeremony.h"
#include "LaginaLighting.h"
#include "LaginaPopulation.h"
#include "LaginaEncounters.h"
#include "LaginaCommands.h"
#include "LaginaAvatarCommands.h"
#include "LaginaTour.h"
#include "RoomShapes.h"
#include "PipecatVoiceComponent.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/InputComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "InputAction.h"
#include "EnhancedPlayerInput.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "NavMesh/NavMeshBoundsVolume.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
#include "ProceduralMeshComponent.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "TimerManager.h"

DEFINE_LOG_CATEGORY_STATIC(LogLagina, Log, All);
namespace
{
FVector Vector(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field)
{
    const auto& A = Obj->GetArrayField(Field);
    return FVector(A[0]->AsNumber(), A[1]->AsNumber(), A.Num() > 2 ? A[2]->AsNumber() : 0);
}
ALaginaSanctuary* Sanctuary(UWorld* World)
{
    if (World) { TActorIterator<ALaginaSanctuary> It(World); if (It) return *It; }
    return nullptr;
}
FAutoConsoleCommandWithWorldAndArgs GoCommand(TEXT("Lagina.Go"), TEXT("Walk to temple, altar, entrance, portico, cella, north, east or west"),
    FConsoleCommandWithWorldAndArgsDelegate::CreateStatic([](const TArray<FString>& Args, UWorld* World) {
        if (auto* S = Sanctuary(World); S && Args.Num()) S->GoTo(Args[0]);
    }));
FAutoConsoleCommandWithWorldAndArgs SayCommand(TEXT("Lagina.Say"), TEXT("Test an avatar voice command as text"),
    FConsoleCommandWithWorldAndArgsDelegate::CreateStatic([](const TArray<FString>& Args, UWorld* World) {
        if (auto* S = Sanctuary(World)) S->Command(FString::Join(Args, TEXT(" ")));
    }));
}

ALaginaSanctuary::ALaginaSanctuary()
{
    PrimaryActorTick.bCanEverTick = true;
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    RootComponent->SetMobility(EComponentMobility::Static);
}
void ALaginaSanctuary::BeginPlay()
{
    Super::BeginPlay();
    BeginTime = GetWorld()->GetTimeSeconds();
    FString Json;
    const FString File = FPaths::ProjectConfigDir() / TEXT("LaginaLayout.json");
    if (!FFileHelper::LoadFileToString(Json, *File) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Layout))
    {
        UE_LOG(LogLagina, Error, TEXT("Cannot load %s"), *File);
        Status = TEXT("Cannot load the sanctuary layout.");
        return;
    }
    const FColor Colors[] = { FColor(240,239,235), FColor(232,230,224), FColor(153,140,115),
        FColor(157,103,77), FColor(91,66,44), FColor(76,90,57), FColor(121,133,95),
        FColor(236,234,228), FColor(246,245,241), FColor(175,118,87) };
    for (int32 I=0; I<UE_ARRAY_COUNT(Colors); ++I)
    {
        const TCHAR* Path=I==2 ? TEXT("/Game/Lagina/Materials/M_LaginaEarth.M_LaginaEarth") :
            (I==3 || I==9) ? TEXT("/Game/Lagina/Materials/M_LaginaClay.M_LaginaClay") : TEXT("/Game/Lagina/Materials/M_LaginaStone.M_LaginaStone");
        auto* Parent=LoadObject<UMaterialInterface>(nullptr,Path);
        auto* Material=Parent ? UMaterialInstanceDynamic::Create(Parent,this) : RoomShapes::Material(this,FLinearColor::FromSRGBColor(Colors[I]),.8);
        Material->SetVectorParameterValue(TEXT("Color"),FLinearColor::FromSRGBColor(Colors[I]));
        Material->SetScalarParameterValue(TEXT("Roughness"),I==2?.95f:.74f);
        Material->SetScalarParameterValue(TEXT("Metallic"),0.f);
        Material->SetScalarParameterValue(TEXT("Specular"),.23f);
        Materials.Add(Material);
    }
    // Entrance finish study uses the same clean white marble palette as the temple.
    // Texture provenance: ArtSource/Portico/Marble012/sources.json.
    auto* PorticoStone=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Lagina/Portico/M_PorticoMarble.M_PorticoMarble"));
    for(int32 I=0;I<3;++I)
    {
        auto* Material=UMaterialInstanceDynamic::Create(PorticoStone?PorticoStone:Materials[0]->Parent.Get(),this);
        Material->SetVectorParameterValue(TEXT("Color"),I==1?FLinearColor(.83,.82,.80):FLinearColor(.88,.875,.855));
        Material->SetScalarParameterValue(TEXT("Roughness"),I==1?.43f:I==2?.42f:.53f);
        Material->SetScalarParameterValue(TEXT("Specular"),.4f);
        Material->SetScalarParameterValue(TEXT("TextureSizeCm"),180.f);
        Materials.Add(Material);
    }
    const auto Spawn = Layout->GetObjectField(TEXT("spawn"));
    PlayerStart = Vector(Spawn, TEXT("location")) * 100 + FVector(0,0,100);
    StartYaw = Spawn->GetNumberField(TEXT("yaw"));
    for(const auto& Value:Layout->GetArrayField(TEXT("processional_path")))
    {
        const auto& P=Value->AsArray();
        ProcessionalWay.Add(FVector(P[0]->AsNumber()*100,P[1]->AsNumber()*100,3.5));
    }
    for (const auto& Entry : Layout->GetArrayField(TEXT("landmarks")))
    {
        const auto O = Entry->AsObject();
        FLaginaLandmark L;
        L.Id = O->GetStringField(TEXT("id")); L.Name = O->GetStringField(TEXT("name"));
        L.Location = Vector(O, TEXT("location")) * 100;
        L.LookAt = Vector(O, TEXT("look_at")) * 100;
        for (const auto& Alias : O->GetArrayField(TEXT("aliases"))) L.Aliases.Add(Alias->AsString());
        Landmarks.Add(L);
    }
    LoadExploration();
    BuildLandscape();
    BuildTemple(Layout->GetObjectField(TEXT("temple")));
    BuildAltar(Layout->GetObjectField(TEXT("altar")));
    BuildEntrance(Layout->GetObjectField(TEXT("propylon")));
    for (const auto& Stoa : Layout->GetArrayField(TEXT("stoas"))) BuildStoa(Stoa->AsObject());
    BuildSouthGateway(Layout->GetObjectField(TEXT("south_gateway")));
    BuildLighting();
    BuildNavigation();
    Ceremony=NewObject<ULaginaCeremony>(this);Ceremony->RegisterComponent();
    if(!FParse::Param(FCommandLine::Get(),TEXT("LaginaNoPopulation")))
    {
        FActorSpawnParameters Params;Params.Owner=this;
        GetWorld()->SpawnActor<ALaginaPopulation>(ALaginaPopulation::StaticClass(),FTransform::Identity,Params);
    }
    if (!FParse::Param(FCommandLine::Get(), TEXT("LaginaNoVoice")) && !FParse::Param(FCommandLine::Get(), TEXT("PipecatNoMicrophone")))
    {
        Voice = NewObject<UPipecatVoiceComponent>(this);
        Voice->StartUrl = TEXT("http://127.0.0.1:7861/start");
        FParse::Value(FCommandLine::Get(), TEXT("LaginaVoiceUrl="), Voice->StartUrl);
        Voice->Transport = EPipecatTransport::WebSocket;
        Voice->bConnectOnBeginPlay = false;
        Voice->bGateMicrophone = false;
        Voice->OnUserTranscript.AddDynamic(this, &ALaginaSanctuary::OnTranscript);
        Voice->OnBotReady.AddDynamic(this, &ALaginaSanctuary::OnVoiceReady);
        Voice->OnError.AddDynamic(this, &ALaginaSanctuary::OnVoiceError);
        Voice->RegisterComponent();
        // Tour binds its delegates before the connection's ready/message callbacks.
    }
    Tour=NewObject<ULaginaTour>(this);Tour->RegisterComponent();Tour->Initialize(this,Voice);
    Encounters=NewObject<ULaginaEncounters>(this);Encounters->RegisterComponent();Encounters->Initialize(this,Voice);
    if(Voice) Voice->Connect();
    else VoiceStatus = TEXT("Voice off · keyboard navigation available");
    UE_LOG(LogLagina, Log, TEXT("Sanctuary built: 36 outer temple columns, 5 steps, 4 stoas, altar and propylon; %d destinations"), Landmarks.Num());
}

// Shared instancing keeps the repeated stones, columns and roof tiles inexpensive.
void ALaginaSanctuary::Shape(int32 Mesh, FVector Center, FVector Size, int32 Material, bool bCollide, FRotator Rotation)
{
    const FString Key = FString::Printf(TEXT("%d_%d_%d"), Mesh, Material, bCollide);
    UInstancedStaticMeshComponent* Batch = Batches.FindRef(Key);
    if (!Batch)
    {
        Batch = NewObject<UInstancedStaticMeshComponent>(this);
        Batch->SetMobility(EComponentMobility::Static);
        Batch->SetupAttachment(RootComponent);
        Batch->SetStaticMesh(RoomShapes::Mesh(static_cast<RoomShapes::EShape>(Mesh)));
        Batch->SetMaterial(0, Materials[Material]);
        Batch->SetCollisionProfileName(bCollide ? TEXT("BlockAll") : TEXT("NoCollision"));
        Batch->SetCanEverAffectNavigation(bCollide);
        Batch->RegisterComponent();
        Batches.Add(Key, Batch);
    }
    Batch->AddInstance(FTransform(Rotation, Center * 100, Size));
}
void ALaginaSanctuary::Box(FVector Center, FVector Size, int32 Material, bool bCollide, FRotator Rotation)
{ Shape(0, Center, Size, Material, bCollide, Rotation); }

bool ALaginaSanctuary::Art(const FString& Name, FVector Center, FVector Scale, FRotator Rotation, int32 Material)
{
    const FString Key=Name+FString::FromInt(Material);
    UInstancedStaticMeshComponent* Batch=Batches.FindRef(Key);
    if(!Batch)
    {
        const FString Path=TEXT("/Game/Lagina/Architecture/")+Name+TEXT(".")+Name;
        auto* Mesh=LoadObject<UStaticMesh>(nullptr,*Path);
        if(!Mesh) return false;
        Batch=NewObject<UInstancedStaticMeshComponent>(this);
        Batch->SetMobility(EComponentMobility::Static);Batch->SetupAttachment(RootComponent);
        Batch->SetStaticMesh(Mesh);Batch->SetMaterial(0,Materials[Material]);
        // Small reliefs need their fine silhouette at ordinary viewing distances.
        if(Name.StartsWith(TEXT("SM_Coffer")) || Name.StartsWith(TEXT("SM_Frieze")) || Name==TEXT("SM_Anthemion") || Name==TEXT("SM_EggDart") || Name==TEXT("SM_Corinthian") || Name==TEXT("SM_LionSpout"))
            Batch->SetLODDistanceScale(.15f);
        Batch->SetCollisionEnabled(ECollisionEnabled::NoCollision);Batch->SetCanEverAffectNavigation(false);
        Batch->RegisterComponent();Batches.Add(Key,Batch);
    }
    Batch->AddInstance(FTransform(Rotation,Center*100,Scale));
    return true;
}
void ALaginaSanctuary::Column(FVector Base, float Height, float Radius, bool bCorinthian, bool bForceIonic, int32 Material)
{
    const bool bIonic=!bCorinthian && (bForceIonic || Height>7);
    const FString Asset=bCorinthian ? TEXT("SM_Corinthian") : bIonic ? TEXT("SM_Ionic") : TEXT("SM_StoaColumn");
    const float NativeRadius=bCorinthian?.45f:bIonic?.40f:.30f, NativeHeight=bCorinthian||bIonic?8.4f:4.8f;
    if(Art(Asset,Base,FVector(Radius/NativeRadius,Radius/NativeRadius,Height/NativeHeight),FRotator::ZeroRotator,Material))
    {
        // Simple hidden collision is independent of decorative leaves and LODs.
        auto* Collision=NewObject<UBoxComponent>(this);Collision->SetupAttachment(RootComponent);
        Collision->SetRelativeLocation((Base+FVector(0,0,Height/2))*100);
        Collision->SetBoxExtent(FVector(Radius*100,Radius*100,Height*50));
        Collision->SetCollisionProfileName(TEXT("BlockAll"));Collision->SetCanEverAffectNavigation(true);Collision->RegisterComponent();
        auto* Plinth=NewObject<UBoxComponent>(this);Plinth->SetupAttachment(RootComponent);
        Plinth->SetRelativeLocation((Base+FVector(0,0,.07))*100);Plinth->SetBoxExtent(FVector(Radius*145,Radius*145,7));
        Plinth->SetCollisionProfileName(TEXT("BlockAll"));Plinth->SetCanEverAffectNavigation(true);Plinth->RegisterComponent();
    }
    else
    {
        Shape(2,Base+FVector(0,0,Height/2),FVector(Radius*2,Radius*2,Height),0,true);
        Box(Base+FVector(0,0,Height-.1),FVector(Radius*3,Radius*3,.2),8,false);
    }
}
void ALaginaSanctuary::Roof(FVector Center, float Length, float Width, float Rise, float Yaw)
{
    const float Slope = FMath::Sqrt(FMath::Square(Width/2)+FMath::Square(Rise));
    const float Angle = FMath::RadiansToDegrees(FMath::Atan2(Rise,Width/2));
    for (int32 Side : {-1,1})
    {
        const FVector Offset = FRotator(0,Yaw,0).RotateVector(FVector(0,Side*Width/4,Rise/2));
        Box(Center+Offset,FVector(Length,Slope,.16),3,false,FRotator(0,Yaw,Side*Angle));
        for (float X=-Length/2+.25; X<Length/2; X+=.65)
        {
            const FVector Tile = FRotator(0,Yaw,0).RotateVector(FVector(X,Side*Width/4,Rise/2+.10));
            Box(Center+Tile,FVector(.055,Slope,.06),9,false,FRotator(0,Yaw,Side*Angle));
        }
        for(float D=.45;D<Width/2;D+=.50)
        {
            const FVector Seam=FRotator(0,Yaw,0).RotateVector(FVector(0,Side*D,Rise*(1-D/(Width/2))+.10));
            Box(Center+Seam,FVector(Length,.035,.025),9,false,FRotator(0,Yaw,Side*Angle));
        }
    }
    Shape(2,Center+FVector(0,0,Rise+.08),FVector(.22,.22,Length),9,false,FRotator(90,Yaw,0));
}
void ALaginaSanctuary::Pediment(FVector Center, float Width, float Rise, bool bReverse)
{
    auto* Mesh = NewObject<UProceduralMeshComponent>(this);
    Mesh->SetupAttachment(RootComponent); Mesh->SetMobility(EComponentMobility::Static);
    // The published elevations show an unsculpted tympanum with a central
    // opening. Model the opening itself instead of painting a dark rectangle.
    const float DoorHalf=.55f, DoorHeight=1.65f;
    TArray<FVector> V;
    for(const FVector2D P : {FVector2D(-Width/2,0),FVector2D(-DoorHalf,0),FVector2D(-DoorHalf,DoorHeight),
        FVector2D(DoorHalf,DoorHeight),FVector2D(DoorHalf,0),FVector2D(Width/2,0),FVector2D(0,Rise)})
        V.Add((Center+FVector(0,P.X,P.Y))*100);
    TArray<int32> T={0,1,2,0,2,6,2,3,6,3,5,6,3,4,5};
    if(!bReverse) for(int32 I=0;I<T.Num();I+=3) Swap(T[I+1],T[I+2]);
    TArray<FVector> Normals;Normals.Init(FVector(bReverse?-1:1,0,0),V.Num());
    Mesh->CreateMeshSection(0,V,T,Normals,TArray<FVector2D>(),TArray<FColor>(),TArray<FProcMeshTangent>(),false);
    Mesh->SetMaterial(0,Materials[0]); Mesh->SetCanEverAffectNavigation(false); Mesh->RegisterComponent();
    const float Slope=FMath::Sqrt(FMath::Square(Width/2)+FMath::Square(Rise));
    const float Angle=FMath::RadiansToDegrees(FMath::Atan2(Rise,Width/2));
    for(int32 Side : {-1,1})
        Box(Center+FVector(bReverse?-.10:.10,Side*Width/4,Rise/2),FVector(.22,Slope,.18),8,false,FRotator(0,0,Side*Angle));
    for(int32 Side : {-1,1})
        Box(Center+FVector(bReverse?-.045:.045,Side*(DoorHalf+.055),DoorHeight/2),FVector(.20,.11,DoorHeight),8,false);
    Box(Center+FVector(bReverse?-.045:.045,0,DoorHeight+.065),FVector(.20,1.32,.13),8,false);
}
void ALaginaSanctuary::BuildTemple(const TSharedPtr<FJsonObject>& D)
{
    const FVector Size = Vector(D,TEXT("platform"));
    const int32 Steps=D->GetIntegerField(TEXT("steps"));
    const float Rise=D->GetNumberField(TEXT("step_rise")), Tread=D->GetNumberField(TEXT("step_tread"));
    for(int32 S=0; S<Steps; ++S) Box(FVector(0,0,(S+.5)*Rise),FVector(Size.X-2*S*Tread,Size.Y-2*S*Tread,Rise),S%2?8:0);
    const float Floor=Steps*Rise;
    const float H=D->GetNumberField(TEXT("shaft_height"))+D->GetNumberField(TEXT("base_height"))+D->GetNumberField(TEXT("capital_height"));
    const float R=D->GetNumberField(TEXT("column_radius"));
    const int32 Long=D->GetIntegerField(TEXT("columns_long")), Short=D->GetIntegerField(TEXT("columns_short"));
    for(int32 I=0; I<Long; ++I) for(int32 Side : {-1,1}) Column(FVector(-11.8+I*23.6/(Long-1),Side*8.355,Floor),H,R,true);
    for(int32 I=1; I<Short-1; ++I) for(int32 Side : {-1,1})
    {
        const float Y=(I-3.5)*2.36+(I<4?-.095:.095);
        Column(FVector(Side*11.8,Y,Floor),H,R,true);
    }
    // The cella and deep pronaos, with an open central doorway for exploration.
    Box(FVector(-7.2,0,Floor+H/2),FVector(.65,8.2,H));
    for(int32 Side : {-1,1}) Box(FVector(.1,Side*3.9,Floor+H/2),FVector(14.6,.65,H));
    for(int32 Side : {-1,1}) Box(FVector(1.4,Side*2.65,Floor+H/2),FVector(.65,2.5,H));
    Box(FVector(1.4,0,Floor+6.4+(H-6.4)/2),FVector(.65,2.8,H-6.4));
    for(int32 Side : {-1,1}) Column(FVector(7.1,Side*2.65,Floor),H,.40,false);
    // Empty cult-statue plinth: no unsupported reconstruction of the lost image.
    Box(FVector(-5.7,0,Floor+.35),FVector(1.8,2.0,.7),1);
    const float Entablature=D->GetNumberField(TEXT("entablature_height"));
    for(int32 Side : {-1,1})
    {
        // Three successively projecting fasciae beneath the narrative frieze.
        for(int32 Course=0;Course<3;++Course)
        {
            Box(FVector(0,Side*8.355,Floor+H+.1+Course*.2),FVector(25,1.00+Course*.065,.20));
            Box(FVector(Side*11.8,0,Floor+H+.1+Course*.2),FVector(1.00+Course*.065,17.8,.20));
        }
        Box(FVector(0,Side*8.355,Floor+H+1.05),FVector(25,1.05,.9),1);
        Box(FVector(0,Side*8.355,Floor+H+1.75),FVector(25.5,1.45,.5),8);
        Box(FVector(Side*11.8,0,Floor+H+1.05),FVector(1.05,17.8,.9),1);
        Box(FVector(Side*11.8,0,Floor+H+1.75),FVector(1.45,18.4,.5),8);
        for(float X=-12; X<=12; X+=.35) Box(FVector(X,Side*8.85,Floor+H+1.55),FVector(.18,.28,.18),8,false);
        for(float Y=-8.5; Y<=8.5; Y+=.35) Box(FVector(Side*12.3,Y,Floor+H+1.55),FVector(.28,.18,.18),8,false);
    }
    // Restored relief coffers: flowers, lyre, vessel, mask, spirals and phiale.
    // Motifs come from IMG_2794–2803; arrangement and restored profiles are interpretive.
    Box(FVector(0,0,Floor+H+.16),FVector(24.5,17.5,.12),1,false);
    int32 Panel=0;
    for(float X=-11.4; X<12; X+=1.2) for(float Y=-7.8; Y<8.1; Y+=1.2)
    {
        Art(FString::Printf(TEXT("SM_Coffer_%d"),(Panel++*5)%8),FVector(X,Y,Floor+H+.10),FVector::OneVector,FRotator(0,0,180));
    }
    BuildFriezes(Floor,H);
    // The excavation account locates anthemia on the inward-facing upper
    // architrave fascia. The exterior frieze is reserved for narrative figures.
    for(int32 Side : {-1,1})
    {
        for(float X=-11.4; X<12; X+=1.2)
        {
            Art(TEXT("SM_Anthemion"),FVector(X,Side*7.79,Floor+H+.49),FVector(1,.26,.65),FRotator(0,Side>0?180:0,90));
            Art(TEXT("SM_EggDart"),FVector(X,Side*9.08,Floor+H+1.92),FVector(1,1,1),FRotator(0,Side>0?0:180,90));
        }
        for(float Y=-7.8; Y<8.1; Y+=1.2)
        {
            Art(TEXT("SM_Anthemion"),FVector(Side*11.235,Y,Floor+H+.49),FVector(1,.26,.65),FRotator(0,Side>0?90:-90,90));
            Art(TEXT("SM_EggDart"),FVector(Side*12.53,Y,Floor+H+1.92),FVector(1,1,1),FRotator(0,Side>0?-90:90,90));
        }
    }
    // Dressed ashlar joints on the cella's outer walls, only millimetres deep.
    for(int32 Side : {-1,1}) for(int32 Course=0; Course<10; ++Course)
    {
        const float Z=Floor+.4+Course*.76;
        Box(FVector(.1,Side*4.228,Z),FVector(14.6,.006,.012),1,false);
        for(float X=-6.7+(Course%2)*.72;X<7.1;X+=1.45)
            Box(FVector(X,Side*4.23,Z+.38),FVector(.009,.007,.74),1,false);
    }
    const float Eave=Floor+H+Entablature, RoofRise=D->GetNumberField(TEXT("roof_rise"));
    // Continuous cornice closes the roof seat above the perimeter entablature.
    Box(FVector(0,0,Eave-.125),FVector(25.7,19.1,.25),8,false);
    Roof(FVector(0,0,Eave),25.7,19.1,RoofRise);
    Pediment(FVector(12.6,0,Eave),18.8,RoofRise,false);
    Pediment(FVector(-12.6,0,Eave),18.8,RoofRise,true);
    // Ceramic cover tiles terminate in palmette antefixes; lion-head spouts
    // follow the side elevation. Fine profiles and exact spacing are interpretive.
    for(int32 Side : {-1,1}) for(float X=-11.7;X<=11.71;X+=.65)
    {
        Art(TEXT("SM_Antefix"),FVector(X,Side*9.55,Eave+.17),FVector::OneVector,FRotator(0,Side>0?0:180,90),3);
        if(FMath::RoundToInt((X+11.7)/.65)%3==0)
            Art(TEXT("SM_LionSpout"),FVector(X,Side*9.61,Eave-.09),FVector::OneVector,FRotator(0,Side>0?0:180,90));
    }
}
void ALaginaSanctuary::BuildFriezes(float Floor, float ColumnHeight)
{
    FString Json;
    TSharedPtr<FJsonObject> Data;
    if(!FFileHelper::LoadFileToString(Json,*(FPaths::ProjectConfigDir()/TEXT("LaginaFriezes.json"))) ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),Data))
    {
        UE_LOG(LogLagina,Error,TEXT("Cannot load the catalogue frieze placement manifest"));
        return;
    }
    // The complete artistic restoration is the normal ancient-world view.
    // Retain the photograph-derived evidence version without overwriting assets.
    TSharedPtr<FJsonObject> Restoration;
    if(!FParse::Param(FCommandLine::Get(),TEXT("LaginaFriezeEvidence")))
    {
        FString RestoredJson;
        if(!FFileHelper::LoadFileToString(RestoredJson,*(FPaths::ProjectConfigDir()/TEXT("LaginaFriezeRestoration.json"))) ||
           !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(RestoredJson),Restoration))
            UE_LOG(LogLagina,Warning,TEXT("Frieze restoration unavailable; displaying surviving compositions"));
    }
    int32 Count=0,Expected=0;
    // FBX preserves X and flips Blender Y. Roll +90 and the outward yaw
    // keep the original figures upright and readable from outside.
    // Restored scenes fill each side once, with narrow dressed joints. Evidence
    // mode keeps the original photographic proportions and missing end lengths.
    for(const FString Side : {TEXT("east"),TEXT("north"),TEXT("west"),TEXT("south"),TEXT("altar")})
    {
        TArray<TSharedPtr<FJsonObject>> Panels;
        const bool bRestored=Restoration.IsValid() && Side!=TEXT("altar");
        const auto Source=bRestored?Restoration:Data;
        const float Height=bRestored?Restoration->GetNumberField(TEXT("height_m")):(Side==TEXT("altar")?.72f:.86f);
        const float Gap=bRestored?Restoration->GetNumberField(TEXT("joint_m")):.018f;
        float Total=0;
        for(const auto& Value : Source->GetArrayField(TEXT("panels")))
        {
            auto P=Value->AsObject();
            if(P->GetStringField(TEXT("side"))!=Side) continue;
            Panels.Add(P);Total+=P->GetNumberField(TEXT("width_m"))*Height+Gap;
        }
        Expected+=Panels.Num();
        const float Span=bRestored?Restoration->GetObjectField(TEXT("spans_m"))->GetNumberField(Side):Total-Gap;
        const float Fit=bRestored?(Span-FMath::Max(0,Panels.Num()-1)*Gap)/(Total-Panels.Num()*Gap):1.f;
        float U=-Span/2;
        for(const auto& P : Panels)
        {
            const float Width=P->GetNumberField(TEXT("width_m"))*Height*Fit;
            const float Mid=U+Width/2, Z=Floor+ColumnHeight+1.05;
            FVector Position;FRotator Rotation;
            if(Side==TEXT("north")) {Position=FVector(-Mid,-8.89,Z);Rotation=FRotator(0,180,90);}
            else if(Side==TEXT("south")) {Position=FVector(Mid,8.89,Z);Rotation=FRotator(0,0,90);}
            else if(Side==TEXT("east")) {Position=FVector(12.335,-Mid,Z);Rotation=FRotator(0,-90,90);}
            else if(Side==TEXT("west")) {Position=FVector(-12.335,Mid,Z);Rotation=FRotator(0,90,90);}
            else
            {
                const auto Altar=Layout->GetObjectField(TEXT("altar"));
                const FRotator Turn(0,Altar->GetNumberField(TEXT("yaw")),0);
                Position=Vector(Altar,TEXT("center"))+Turn.RotateVector(FVector(7.185,-Mid,2.62));
                Rotation=FRotator(0,Turn.Yaw-90,90);
            }
            if(Art(P->GetStringField(TEXT("asset")),Position,FVector(Height*Fit,Height,Height),Rotation)) ++Count;
            U+=Width+Gap;
        }
        if(bRestored) UE_LOG(LogLagina,Log,TEXT("Restored frieze %s: %d unique sections across %.2f m"),*Side,Panels.Num(),Span);
    }
    UE_LOG(LogLagina,Log,TEXT("%s reliefs: %d of %d unique panels loaded"),Restoration.IsValid()?TEXT("Restoration and altar"):TEXT("Catalogue"),Count,Expected);
    if(Count>0 && Count!=Expected) UE_LOG(LogLagina,Warning,TEXT("Some optional Lagina frieze meshes are missing"));
}
void ALaginaSanctuary::BuildLandscape()
{
    BuildSouthGround();
    // Fine stone jointing near the temple makes scale legible without modern ruins.
    for(int32 X=-16; X<17; ++X) for(int32 Y=-13; Y<14; ++Y)
    {
        if (FMath::Abs(X)<14 && FMath::Abs(Y)<11) continue;
        Box(FVector(X+.5,Y+.5,.015),FVector(.985,.985,.03),(X+Y)%3?7:1,false);
    }
    FRandomStream Random(271026);
    for(int32 I=0; I<70; ++I)
    {
        const float A=Random.FRandRange(0,2*PI), Distance=Random.FRandRange(120,280);
        const FVector C(FMath::Cos(A)*Distance,FMath::Sin(A)*Distance,0);
        const float H=Random.FRandRange(4.0,7.0);
        const FVector Scale(H/5.5);const FRotator Turn(0,Random.FRandRange(0,360),0);
        Art(TEXT("SM_OliveWood"),C,Scale,Turn,4);
        Art(TEXT("SM_OliveLeaves"),C,Scale,Turn,I%2?5:6);
    }
    // Interpretive olive shade beside the outer approach, clear of the gateway.
    for(const FVector C:{FVector(78,71,0),FVector(83,59,0)})
    {
        Art(TEXT("SM_OliveWood"),C,FVector(.86),FRotator(0,37,0),4);
        Art(TEXT("SM_OliveLeaves"),C,FVector(.86),FRotator(0,37,0),6);
    }
    for(int32 I=0; I<24; ++I)
    {
        const float A=2*PI*I/24;
        Shape(1,FVector(FMath::Cos(A)*650,FMath::Sin(A)*650,-20),FVector(380,320,Random.FRandRange(100,190)),I%2?5:6,false);
    }
}
void ALaginaSanctuary::BuildLighting()
{
    // The house's cinematic shadow settings force heavy upscaling outdoors on this Mac.
    auto Set=[](const TCHAR* Name,float Value){if(auto* C=IConsoleManager::Get().FindConsoleVariable(Name))C->Set(Value,ECVF_SetByCode);};
    Set(TEXT("r.DynamicRes.MinScreenPercentage"),75);
    Set(TEXT("r.DynamicRes.FrameTimeBudget"),20);
    Set(TEXT("r.Shadow.Virtual.SMRT.RayCountDirectional"),4);
    Set(TEXT("r.Shadow.Virtual.SMRT.SamplesPerRayDirectional"),4);
    Set(TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectional"),0);
    Set(TEXT("r.Lumen.ScreenProbeGather.DownsampleFactor"),16);
    Lighting=NewObject<ULaginaLighting>(this);Lighting->RegisterComponent();Lighting->Initialize();
}
void ALaginaSanctuary::SetNightMode(bool bEnabled)
{
    if(Lighting)Lighting->SetNight(bEnabled);
    if(Tour)Tour->Sync();
    AvatarNextState=0;
}
bool ALaginaSanctuary::IsNightMode() const
{
    return Lighting && Lighting->IsNight();
}
void ALaginaSanctuary::BuildNavigation()
{
    auto* Bounds=GetWorld()->SpawnActor<ANavMeshBoundsVolume>();
    auto* BoxBounds=NewObject<UBoxComponent>(Bounds);
    BoxBounds->SetupAttachment(Bounds->GetRootComponent()); BoxBounds->SetBoxExtent(FVector(11000,9000,1600));
    BoxBounds->SetCollisionEnabled(ECollisionEnabled::NoCollision); BoxBounds->SetCanEverAffectNavigation(false); BoxBounds->RegisterComponent();
    if(auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld()))
    {
        Nav->OnNavigationBoundsUpdated(Bounds);
        Nav->GetDefaultNavDataInstance(FNavigationSystem::Create);
        Nav->Build();
    }
}

void ALaginaSanctuary::GoTo(const FString& Id,bool bRun)
{
    if(Tour && Tour->IsActive()) {Tour->Visit(Id);return;}
    auto* Player=UGameplayStatics::GetPlayerCharacter(this,0);
    auto* PC=UGameplayStatics::GetPlayerController(this,0);
    if(!Player || !PC) return;
    const auto* L=FindAvatarTarget(Id);
    if(!L) {Status=TEXT("Unknown destination. Press H for the destination list.");return;}
    StopWalking();
    SetOverview(false);
    auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    FNavLocation Goal;
    if(!Nav || !Nav->ProjectPointToNavigation(L->Location,Goal,FVector(130,130,300)))
    {Status=TEXT("Navigation is preparing. Try again in a moment.");return;}
    if(FVector::Dist2D(Player->GetActorLocation(),Goal.Location)<65 && FMath::Abs(Player->GetActorLocation().Z-Goal.Location.Z)<130)
    {Destination=L->Id;Status=TEXT("Arrived at ")+L->Name;return;}
    UNavigationPath* Path=UNavigationSystemV1::FindPathToLocationSynchronously(this,Player->GetActorLocation(),Goal.Location,Player);
    if(!Path || !Path->IsValid() || Path->IsPartial() || Path->PathPoints.Num()<2)
    {Status=TEXT("No complete walkable route from here. Move into the courtyard and try again.");return;}
    Route=Path->PathPoints; RouteAt=1; Destination=L->Id; bWalking=true;
    SetVoicePace(bRun);
    LastProgressTime=GetWorld()->GetTimeSeconds(); LastProgressLocation=Player->GetActorLocation();
    Status=FString::Printf(TEXT("Walking to %s · Space or WASD stops navigation"),*L->Name);
    UE_LOG(LogLagina,Log,TEXT("Walking to %s: %d route points, %.1f m"),*L->Id,Route.Num(),Path->GetPathLength()/100);
}
void ALaginaSanctuary::StopWalking()
{
    CancelAvatarPlan();
    bWalking=false; Route.Reset();VoiceMove=FVector2D::ZeroVector;bTurningView=false;
    VoiceTurnRate=FVector2D::ZeroVector;VoiceDistanceRemaining=-1;RestoreVoicePace();
    if(auto* Player=UGameplayStatics::GetPlayerCharacter(this,0))
    {Player->ConsumeMovementInputVector();Player->GetCharacterMovement()->StopMovementImmediately();}
    Status=TEXT("Stopped. Explore with WASD, or choose another destination.");
}
bool ALaginaSanctuary::ApplyAvatarCommand(const TSharedPtr<FJsonObject>& Data)
{
    FLaginaAvatarCommand C;
    if(!Data || !ParseLaginaAvatarCommand(*Data,C))return false;
    // Scenery changes do not interrupt movement, a conversation or a tour stop.
    if(C.Action==TEXT("lighting"))
    {SetNightMode(C.Mode==TEXT("toggle")?!IsNightMode():C.Mode==TEXT("night"));return true;}
    auto SceneryResult=[&](bool Applied)
    {
        AvatarNextState=0;if(Tour)Tour->Sync();
        if(!Applied && !bApplyingAvatarPlan && Voice && Voice->IsReady())
        {
            auto Error=MakeShared<FJsonObject>();Error->SetStringField(TEXT("action"),C.Action);
            FString Json;FJsonSerializer::Serialize(Error,TJsonWriterFactory<>::Create(&Json));Voice->SendClientMessage(TEXT("scenery-error"),Json);
        }
        return Applied;
    };
    if(C.Action==TEXT("procession"))return SceneryResult(Ceremony && Ceremony->Procession(C.Mode));
    if(C.Action==TEXT("place_pomegranate"))return SceneryResult(Ceremony && Ceremony->PlaceFruit(C.Mode,C.Index));
    if(C.Action==TEXT("undo_placement"))return SceneryResult(Ceremony && Ceremony->UndoFruit());
    // A delayed free-exploration response must not take over a newly begun tour.
    if(Tour && Tour->IsActive() && C.Action!=TEXT("stop"))return false;
    auto* PC=UGameplayStatics::GetPlayerController(this,0);
    if(!PC || !Avatar)return false;
    if(!bApplyingAvatarPlan)CancelAvatarPlan(TEXT("superseded"));
    if(C.Action==TEXT("stop")) {StopWalking();if(Tour)Tour->Pause();}
    else if(C.Action==TEXT("move")) StartVoiceMove(C.Direction,C.bRun,C.DistanceM);
    else if(C.Action==TEXT("pace"))
    {if(IsVoiceWalking() || bWalking)SetVoicePace(C.bRun);else if(C.bRun)StartVoiceMove(FVector2D(1,0),true);else return false;}
    else if(C.Action==TEXT("go_to"))
    {GoTo(C.Destination,C.bRun);if(!bWalking && !Status.StartsWith(TEXT("Arrived at")))return false;}
    else if(C.Action==TEXT("exit_area"))
    {
        const auto Area=AvatarState()->GetObjectField(TEXT("area"));const auto& Exits=Area->GetArrayField(TEXT("exits"));
        if(Exits.IsEmpty())return false;
        FString Exit=Exits[0]->AsString();
        if(C.Mode==TEXT("building"))for(const auto& E:Exits)if(E->AsString()==TEXT("temple_exit"))Exit=E->AsString();
        GoTo(Exit,C.bRun);if(!bWalking && !Status.StartsWith(TEXT("Arrived at")))return false;
    }
    else if(C.Action==TEXT("turn")) TurnView(C.Yaw,C.Pitch,false,true);
    else if(C.Action==TEXT("level_view")) TurnView(0,0,true,true);
    else if(C.Action==TEXT("continuous_turn"))
    {SetOverview(false);bTurningView=false;VoiceTurnRate=FVector2D(C.Yaw,C.Pitch);}
    else if(C.Action==TEXT("stop_looking")) {bTurningView=false;VoiceTurnRate=FVector2D::ZeroVector;}
    else if(C.Action==TEXT("face"))
    {
        const auto* L=FindAvatarTarget(C.Destination);
        if(!L)return false;
        SetOverview(false);VoiceTurnRate=FVector2D::ZeroVector;
        TurnTarget=(L->LookAt-PC->PlayerCameraManager->GetCameraLocation()).Rotation();
        TurnTarget.Pitch=FMath::Clamp(FRotator::NormalizeAxis(TurnTarget.Pitch),-75.,75.);TurnTarget.Roll=0;bTurningView=true;
    }
    else if(C.Action==TEXT("jump"))
    {
        SetOverview(false);Avatar->Jump();
        FTimerHandle ReleaseJump;
        GetWorldTimerManager().SetTimer(ReleaseJump,FTimerDelegate::CreateWeakLambda(Avatar.Get(),[Player=Avatar.Get()](){Player->StopJumping();}),.2f,false);
    }
    else if(C.Action==TEXT("pointer")) {if(C.Mode==TEXT("release"))ReleasePointer();else ResumeMouseLook();}
    else if(C.Action==TEXT("help")) bShowMap=C.Mode==TEXT("toggle")?!bShowMap:C.Mode==TEXT("show");
    else if(C.Action==TEXT("detail")) ShowDetail(C.Mode==TEXT("index")?C.Index:DetailView+(C.Mode==TEXT("previous")?-1:1));
    else if(C.Action==TEXT("view"))
    {
        if(C.Mode==TEXT("first_person"))SetFirstPerson(true);
        else if(C.Mode==TEXT("third_person"))SetFirstPerson(false);
        else if(C.Mode==TEXT("toggle"))SetFirstPerson(!bFirstPerson);
        else SetOverview(C.Mode==TEXT("map"));
    }
    UE_LOG(LogLagina,Log,TEXT("Free exploration voice control: %s"),*C.Action);
    return true;
}
void ALaginaSanctuary::Command(const FString& Text)
{
    if(Encounters && Encounters->Handle(Text)) return;
    if(Tour && Tour->Handle(Text)) return;
    const FString Words=LaginaCommands::Normalize(Text);
    if(LaginaCommands::IsNegated(Words))
    {Status=TEXT("No movement started.");return;}
    const ELaginaCommand Control=LaginaCommands::Parse(Text);
    // Older router replies obey the same free-exploration boundary as the
    // structured protocol, including replies that arrive after a tour starts.
    if(Tour && Tour->IsActive() && Control>=ELaginaCommand::Forward && Control<=ELaginaCommand::LookAhead)return;
    switch(Control)
    {
        case ELaginaCommand::Stop: StopWalking();if(Tour) Tour->Pause();return;
        case ELaginaCommand::FirstPerson: SetFirstPerson(true);return;
        case ELaginaCommand::ThirdPerson: SetFirstPerson(false);return;
        case ELaginaCommand::SwitchView: SetFirstPerson(!bFirstPerson);return;
        case ELaginaCommand::Forward: StartVoiceMove(FVector2D(1,0));return;
        case ELaginaCommand::Backward: StartVoiceMove(FVector2D(-1,0));return;
        case ELaginaCommand::Left: StartVoiceMove(FVector2D(0,-1));return;
        case ELaginaCommand::Right: StartVoiceMove(FVector2D(0,1));return;
        case ELaginaCommand::TurnLeft: TurnView(-90,0);return;
        case ELaginaCommand::TurnRight: TurnView(90,0);return;
        case ELaginaCommand::TurnAround: TurnView(180,0);return;
        case ELaginaCommand::LookUp: TurnView(0,20);return;
        case ELaginaCommand::LookDown: TurnView(0,-20);return;
        case ELaginaCommand::LookAhead: TurnView(0,0,true);return;
        case ELaginaCommand::Map: SetOverview(!bOverview);return;
        case ELaginaCommand::ReturnToAvatar: SetOverview(false);return;
        default: break;
    }
    const FString Padded=TEXT(" ")+Words+TEXT(" ");
    bool bMove=false;
    for(const TCHAR* Prefix : {TEXT("go to "),TEXT("go into "),TEXT("walk to "),TEXT("walk into "),TEXT("take me to "),TEXT("head to "),TEXT("return to "),TEXT("visit "),TEXT("move to "),TEXT("enter "),TEXT("approach "),TEXT("show me ")})
        bMove|=Words.StartsWith(Prefix);
    if(!bMove) {Status=TEXT("Try: ‘First person’, ‘Move forward’, ‘Take me to the temple’, or ‘Stop’.");return;}
    // More specific destinations (inside / portico) precede the generic temple.
    for(const FString& Priority : {FString(TEXT("cella")),FString(TEXT("portico")),FString(TEXT("south_gate")),FString(TEXT("entrance")),FString(TEXT("altar")),FString(TEXT("north")),FString(TEXT("east")),FString(TEXT("west")),FString(TEXT("temple"))})
        for(const auto& L : Landmarks) if(L.Id==Priority) for(const auto& Alias : L.Aliases)
            if(Padded.Contains(TEXT(" ")+Alias+TEXT(" "))) {GoTo(L.Id);return;}
    Status=TEXT("Name a destination: temple, altar, entrance, portico, inner chamber, or a colonnade.");
}
void ALaginaSanctuary::OnTranscript(const FString& Text,bool bFinal)
{
    Transcript=Text;
    // Stop is useful before endpoint detection; movement waits for a final transcript.
    if(!bFinal && LaginaCommands::Parse(Text)==ELaginaCommand::Stop) {Command(TEXT("stop"));return;}
    // A conversational server routes final utterances once, keeping questions out of locomotion.
    if(bFinal && (!Tour || !Tour->RoutesVoice())) {UE_LOG(LogLagina,Log,TEXT("Avatar command: %s"),*Text);Command(Text);}
}
void ALaginaSanctuary::OnVoiceReady() {VoiceStatus=TEXT("Voice ready · say start the guided tour, or a movement command");if(Tour) Tour->Sync();SendAvatarState();}
void ALaginaSanctuary::OnVoiceError(const FString& Error)
{
    if(Tour) Tour->Pause();
    if(IsVoiceWalking() || bWalking || bTurningView || !VoiceTurnRate.IsNearlyZero() || !AvatarPlan.IsEmpty()) StopWalking();
    VoiceStatus=TEXT("Voice unavailable · use WASD and V"); UE_LOG(LogLagina,Warning,TEXT("Voice: %s"),*Error);
}

void ALaginaSanctuary::InitializePlayer(ACharacter* Player)
{
    if(!Player || FirstPersonCamera) return;
    Avatar=Player;
    MovementAction=LoadObject<UInputAction>(nullptr,TEXT("/Game/Input/Actions/IA_Move.IA_Move"));
    ThirdPersonCamera=Player->FindComponentByClass<UCameraComponent>();
    bOriginalControllerYaw=Player->bUseControllerRotationYaw;
    bOriginalOrientToMovement=Player->GetCharacterMovement()->bOrientRotationToMovement;
    bOriginalOwnerNoSee=Player->GetMesh()->bOwnerNoSee;
    bOriginalCastHiddenShadow=Player->GetMesh()->bCastHiddenShadow;
    FirstPersonCamera=NewObject<UCameraComponent>(Player,TEXT("LaginaEyeCamera"));
    FirstPersonCamera->SetupAttachment(Player->GetRootComponent());
    // Fixed 1.70 m eye height above the capsule's feet, without animation head bob.
    FirstPersonCamera->SetRelativeLocation(FVector(0,0,170-Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()));
    FirstPersonCamera->bUsePawnControlRotation=true;
    FirstPersonCamera->bAutoActivate=false;
    FirstPersonCamera->SetFieldOfView(85);
    FirstPersonCamera->bConstrainAspectRatio=false;
    FirstPersonCamera->RegisterComponent();
    Player->GetCharacterMovement()->MaxWalkSpeed=220;
    bFirstPerson=!FParse::Param(FCommandLine::Get(),TEXT("LaginaThirdPerson"));
    ApplyPerspective();
    if(auto* PC=Cast<APlayerController>(Player->GetController()))
    {
        FRotator R=PC->GetControlRotation();R.Pitch=0;PC->SetControlRotation(R);
        PC->SetViewTarget(Player);
        // Consume these keys before the template pawn. Game-and-UI mode still
        // delivers a click in the viewport, so no overlay is needed to resume.
        InputPriority=100;
        EnableInput(PC);
        InputComponent->BindKey(EKeys::Escape,IE_Pressed,this,&ALaginaSanctuary::ReleasePointer);
        InputComponent->BindKey(EKeys::LeftMouseButton,IE_Pressed,this,&ALaginaSanctuary::ResumeMouseLook);
    }
    UE_LOG(LogLagina,Log,TEXT("Avatar controls ready: first person=%d, eye height=170 cm, V switches view"),bFirstPerson);
}

bool ALaginaSanctuary::HasManualMovementInput() const
{
    // Read the same mapped action as the pawn: arrows, WASD and gamepad input
    // all count. Automatic AddMovementInput calls do not activate this action.
    if(!Avatar || !MovementAction) return false;
    const auto* PC=Cast<APlayerController>(Avatar->GetController());
    const auto* Input=PC?Cast<UEnhancedPlayerInput>(PC->PlayerInput):nullptr;
    return Input && Input->GetActionValue(MovementAction).IsNonZero();
}

void ALaginaSanctuary::ReleasePointer()
{
    if(bPointerReleased) return;
    if(auto* PC=UGameplayStatics::GetPlayerController(this,0))
    {
        bPointerReleased=true;
        PC->SetIgnoreLookInput(true);
        PC->bShowMouseCursor=true;
        FInputModeGameAndUI Mode;
        Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
        Mode.SetHideCursorDuringCapture(false);
        PC->SetInputMode(Mode);
        UE_LOG(LogLagina,Log,TEXT("Pointer released: click inside the world to resume mouse-look"));
    }
}

void ALaginaSanctuary::ResumeMouseLook()
{
    if(!bPointerReleased) return;
    if(auto* PC=UGameplayStatics::GetPlayerController(this,0))
    {
        bPointerReleased=false;
        // Ignore-look is a counter in Unreal; balance only our own release.
        PC->SetIgnoreLookInput(false);
        PC->bShowMouseCursor=false;
        PC->SetInputMode(FInputModeGameOnly());
        UE_LOG(LogLagina,Log,TEXT("Pointer captured: mouse-look resumed"));
    }
}

void ALaginaSanctuary::ApplyPerspective()
{
    if(!Avatar || !FirstPersonCamera) return;
    const bool bEyes=bFirstPerson && !bOverview && DetailView<0;
    FirstPersonCamera->SetActive(bEyes);
    if(ThirdPersonCamera) ThirdPersonCamera->SetActive(!bEyes);
    Avatar->bUseControllerRotationYaw=bEyes?true:bOriginalControllerYaw;
    Avatar->GetCharacterMovement()->bOrientRotationToMovement=bEyes?false:bOriginalOrientToMovement;
    // Keep a human shadow, but prevent the camera seeing inside the mannequin.
    Avatar->GetMesh()->SetOwnerNoSee(bEyes?true:bOriginalOwnerNoSee);
    Avatar->GetMesh()->SetCastHiddenShadow(bEyes?true:bOriginalCastHiddenShadow);
}

void ALaginaSanctuary::SetFirstPerson(bool bEnabled)
{
    bFirstPerson=bEnabled;
    SetOverview(false);
    Status=bFirstPerson?TEXT("First-person view"):TEXT("Third-person view");
    UE_LOG(LogLagina,Log,TEXT("Perspective: %s"),bFirstPerson?TEXT("first person"):TEXT("third person"));
}

void ALaginaSanctuary::StartVoiceMove(FVector2D Direction,bool bRun,float DistanceM)
{
    if(Tour && Tour->IsActive()) {Tour->Follow(false);Tour->Pause();}
    StopWalking();SetOverview(false);VoiceMove=Direction.GetSafeNormal();SetVoicePace(bRun);
    VoiceDistanceRemaining=DistanceM>0?DistanceM*100:-1;
    LastProgressTime=GetWorld()->GetTimeSeconds();
    if(Avatar) VoiceLastLocation=LastProgressLocation=Avatar->GetActorLocation();
    Status=TEXT("Walking · say ‘Stop’ to stop");
    UE_LOG(LogLagina,Log,TEXT("Voice movement: forward=%.0f right=%.0f"),Direction.X,Direction.Y);
}

void ALaginaSanctuary::SetVoicePace(bool bRun)
{
    if(!Avatar)return;
    auto* Movement=Avatar->GetCharacterMovement();
    if(!bVoiceSpeedOverride) {VoiceSavedWalkSpeed=Movement->MaxWalkSpeed;bVoiceSpeedOverride=true;}
    VoiceTravelSpeed=VoiceSavedWalkSpeed*(bRun?2.f:1.f);
    Movement->MaxWalkSpeed=VoiceTravelSpeed;
}
void ALaginaSanctuary::RestoreVoicePace()
{
    if(bVoiceSpeedOverride && Avatar)Avatar->GetCharacterMovement()->MaxWalkSpeed=VoiceSavedWalkSpeed;
    bVoiceSpeedOverride=false;
}
void ALaginaSanctuary::TurnView(float Yaw,float Pitch,bool bLevel,bool bKeepMoving)
{
    if(Tour && Tour->IsActive()) {Tour->Follow(false);Tour->Pause();}
    if(!bKeepMoving)StopWalking();
    VoiceTurnRate=FVector2D::ZeroVector;SetOverview(false);
    if(auto* PC=UGameplayStatics::GetPlayerController(this,0))
    {
        TurnTarget=PC->GetControlRotation();TurnTarget.Normalize();
        TurnTarget.Yaw=FRotator::NormalizeAxis(TurnTarget.Yaw+Yaw);
        TurnTarget.Pitch=bLevel?0:FMath::Clamp(TurnTarget.Pitch+Pitch,-75.,75.);
        TurnTarget.Roll=0;bTurningView=true;
        UE_LOG(LogLagina,Log,TEXT("Voice look: yaw %.1f, pitch %.1f"),TurnTarget.Yaw,TurnTarget.Pitch);
    }
}
void ALaginaSanctuary::SetOverview(bool bEnabled)
{
    auto* PC=UGameplayStatics::GetPlayerController(this,0); if(!PC) return;
    DetailView=-1;
    bOverview=bEnabled;
    ApplyPerspective();
    if(bEnabled)
    {
        if(Tour && Tour->IsActive()) Tour->Pause();
        StopWalking();
        if(!OverviewCamera)
        {
            auto* Camera=GetWorld()->SpawnActor<ACameraActor>(FVector(1600,0,19000),FRotator(-90,-90,0));
            Camera->GetCameraComponent()->SetProjectionMode(ECameraProjectionMode::Orthographic);
            Camera->GetCameraComponent()->SetOrthoWidth(29000);
            Camera->GetCameraComponent()->bConstrainAspectRatio=false;
            OverviewCamera=Camera;
        }
        PC->SetViewTargetWithBlend(OverviewCamera,.45);
        Status=TEXT("Sanctuary overview · M returns to your avatar");
    }
    else PC->SetViewTargetWithBlend(PC->GetPawn(),.35);
}
void ALaginaSanctuary::ShowDetail(int32 Index)
{
    auto* PC=UGameplayStatics::GetPlayerController(this,0);if(!PC)return;
    StopWalking();bOverview=false;DetailView=(Index%14+14)%14;
    ApplyPerspective();
    const FVector Positions[]={FVector(32,-29,11),FVector(15.2,-11.8,10.2),FVector(10,-1.2,6.2),FVector(32,-27,7),FVector(28,29,7),FVector(-17,-1,11.6),FVector(1,-14,11.6),FVector(18,0,11.6),FVector(0,14,11.6),FVector(67,64,9),FVector(43,28,6),FVector(45,44,4.45),FVector(113,-13,4.3),FVector(59.8,46.8,4.45)};
    const FVector Targets[]={FVector(0,0,6.6),FVector(11.8,-8.355,9.2),FVector(9,.1,10.4),FVector(47,-9,3.8),FVector(-15,52,5),FVector(-12.4,0,10.95),FVector(0,-8.9,10.95),FVector(12.4,0,10.95),FVector(0,8.9,10.95),FVector(57.5,47,6.5),FVector(57.5,44,6.0),FVector(22,48,5.1),FVector(94.5,-25,2.7),FVector(54,40.5,4.25)};
    const TCHAR* Names[]={TEXT("Temple architecture"),TEXT("Carved Corinthian capital"),TEXT("Restored ceiling reliefs"),TEXT("Altar and sanctuary"),TEXT("West colonnade"),TEXT("West frieze — Gigantomachy"),TEXT("North frieze"),TEXT("East frieze"),TEXT("South frieze"),TEXT("Rounded processional entrance"),TEXT("Gateway and descending stair"),TEXT("Inside the west stoa"),TEXT("South gateway and lateral stairs"),TEXT("Entrance marble at eye level")};
    if(!DetailCamera)
    {
        auto* Camera=GetWorld()->SpawnActor<ACameraActor>();
        Camera->GetCameraComponent()->SetFieldOfView(58);
        Camera->GetCameraComponent()->bConstrainAspectRatio=false;
        DetailCamera=Camera;
    }
    DetailCamera->SetActorLocationAndRotation(Positions[DetailView]*100,(Targets[DetailView]-Positions[DetailView]).Rotation());
    PC->SetViewTargetWithBlend(DetailCamera,.5);
    Status=FString(Names[DetailView])+TEXT(" · C next view · WASD returns to your avatar");
}
void ALaginaSanctuary::NavigationCheck()
{
    if(bCheckedNavigation || GetWorld()->GetTimeSeconds()-BeginTime<8 || UNavigationSystemV1::IsNavigationBeingBuilt(this)) return;
    bCheckedNavigation=true;
    auto* Player=UGameplayStatics::GetPlayerCharacter(this,0);
    if(!Player) return;
    int32 Complete=0;
    for(const auto& L : Landmarks)
    {
        auto* Path=UNavigationSystemV1::FindPathToLocationSynchronously(this,Player->GetActorLocation(),L.Location,Player);
        const bool bValid=Path && Path->IsValid() && !Path->IsPartial() && Path->PathPoints.Num()>1;
        Complete+=bValid;
        UE_LOG(LogLagina,Log,TEXT("Navigation check %s: %s"),*L.Id,bValid?TEXT("PASS"):TEXT("FAIL"));
    }
    UE_LOG(LogLagina,Log,TEXT("Navigation validation: %d/%d destinations reachable"),Complete,Landmarks.Num());
    FString Test;
    if(FParse::Value(FCommandLine::Get(),TEXT("LaginaWalkTest="),Test)) GoTo(Test);
    else if(FParse::Value(FCommandLine::Get(),TEXT("LaginaView="),Test)) ShowDetail(FCString::Atoi(*Test));
}
void ALaginaSanctuary::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    auto* PC=UGameplayStatics::GetPlayerController(this,0);
    auto* Player=UGameplayStatics::GetPlayerCharacter(this,0);
    if(!PC || !Player) return;
    NavigationCheck();
    ReviewVisuals(DeltaSeconds);
    const bool bManualMovement=HasManualMovementInput();
    if(bManualMovement && !bAvatarWasManual)CancelAvatarPlan(TEXT("manual"));
    bAvatarWasManual=bManualMovement;
    if(Tour)
    {
        if(PC->WasInputKeyJustPressed(EKeys::T)) {if(!Tour->IsActive()) Tour->Start();else if(Tour->IsPaused()) Tour->Resume();else Tour->Pause();}
        if(PC->WasInputKeyJustPressed(EKeys::N)) Tour->Next();
        if(PC->WasInputKeyJustPressed(EKeys::F)) Tour->Follow(!Tour->IsFollowing());
    }
    if(PC->WasInputKeyJustPressed(EKeys::E) && Encounters) Encounters->Toggle();
    if(PC->WasInputKeyJustPressed(EKeys::C)) ShowDetail(DetailView+1);
    if(PC->WasInputKeyJustPressed(EKeys::M)) SetOverview(!bOverview);
    if(PC->WasInputKeyJustPressed(EKeys::L)) SetNightMode(!IsNightMode());
    if(Ceremony && PC->WasInputKeyJustPressed(EKeys::P))
    {
        const FString Phase=Ceremony->GetPhase();
        Ceremony->Procession(PC->IsInputKeyDown(EKeys::LeftShift)?TEXT("stop"):Phase==TEXT("walking")?TEXT("pause"):(Phase==TEXT("paused") || Phase==TEXT("blocked"))?TEXT("resume"):TEXT("start"));
    }
    if(Ceremony && PC->WasInputKeyJustPressed(EKeys::O))Ceremony->PlaceFruit(TEXT("there"),1);
    if(Ceremony && PC->WasInputKeyJustPressed(EKeys::BackSpace))Ceremony->UndoFruit();
    if(PC->WasInputKeyJustPressed(EKeys::H)) bShowMap=!bShowMap;
    if(PC->WasInputKeyJustPressed(EKeys::V)) SetFirstPerson(!bFirstPerson);
    const FKey Keys[]={EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five,EKeys::Six,EKeys::Seven,EKeys::Eight,EKeys::Nine};
    for(int32 I=0; I<Landmarks.Num() && I<UE_ARRAY_COUNT(Keys); ++I) if(PC->WasInputKeyJustPressed(Keys[I])) GoTo(Landmarks[I].Id);
    if((bOverview || DetailView>=0) && bManualMovement)
        SetOverview(false);
    if((bWalking || IsVoiceWalking() || bTurningView || !VoiceTurnRate.IsNearlyZero() || !AvatarPlan.IsEmpty()) && (bManualMovement || PC->WasInputKeyJustPressed(EKeys::SpaceBar)))
        StopWalking();
    float MouseX=0,MouseY=0;PC->GetInputMouseDelta(MouseX,MouseY);
    const bool bMouseLook=!bPointerReleased && !PC->IsLookInputIgnored() && FMath::Abs(MouseX)+FMath::Abs(MouseY)>.1f;
    if(bMouseLook && (!bAvatarWasMouse || !AvatarPlan.IsEmpty()))CancelAvatarPlan(TEXT("manual_look"));
    bAvatarWasMouse=bMouseLook;
    if(bMouseLook) {bTurningView=false;VoiceTurnRate=FVector2D::ZeroVector;}
    TickAvatarPlan();
    if(!VoiceTurnRate.IsNearlyZero())
    {
        FRotator R=PC->GetControlRotation();R.Normalize();
        R.Yaw=FRotator::NormalizeAxis(R.Yaw+VoiceTurnRate.X*DeltaSeconds);
        R.Pitch=FMath::Clamp(R.Pitch+VoiceTurnRate.Y*DeltaSeconds,-75.,75.);R.Roll=0;
        PC->SetControlRotation(R);
    }
    if(bTurningView)
    {
        const FRotator R=FMath::RInterpConstantTo(PC->GetControlRotation(),TurnTarget,DeltaSeconds,150);
        PC->SetControlRotation(R);
        if(R.Equals(TurnTarget,.1)) bTurningView=false;
    }
    if(IsVoiceWalking())
    {
        if(VoiceDistanceRemaining>=0)
        {
            VoiceDistanceRemaining-=FVector::Dist2D(VoiceLastLocation,Player->GetActorLocation());
            VoiceLastLocation=Player->GetActorLocation();
            if(VoiceDistanceRemaining<=2) {FinishVoiceMotion(true);return;}
            Player->GetCharacterMovement()->MaxWalkSpeed=FMath::Min(VoiceTravelSpeed,VoiceDistanceRemaining/FMath::Max(DeltaSeconds,.001f));
        }
        const double Now=GetWorld()->GetTimeSeconds();
        if(FVector::Dist2D(LastProgressLocation,Player->GetActorLocation())>10)
        {LastProgressLocation=Player->GetActorLocation();LastProgressTime=Now;}
        if(Now-LastProgressTime>1.0)
        {FinishVoiceMotion(false,TEXT("blocked"));Status=TEXT("Path blocked. Turn or choose a destination.");UE_LOG(LogLagina,Log,TEXT("Voice movement stopped at obstacle"));return;}
        const FRotator Heading(0,PC->GetControlRotation().Yaw,0);
        Player->AddMovementInput(Heading.RotateVector(FVector(VoiceMove.X,VoiceMove.Y,0)));
        return;
    }
    if(!bWalking || !Route.IsValidIndex(RouteAt)) return;
    FVector Offset=Route[RouteAt]-Player->GetActorLocation(); Offset.Z=0;
    if(Offset.Size()<65)
    {
        if(++RouteAt>=Route.Num())
        {
            FinishVoiceMotion(true);
            const auto* L=FindAvatarTarget(Destination);
            if(L)
            {
                Status=TEXT("Arrived at ")+L->Name;
                FRotator Aim=(L->LookAt-Player->GetActorLocation()).Rotation(); Aim.Pitch=FMath::Clamp(Aim.Pitch,-15.,15.);
                PC->SetControlRotation(Aim);
            }
            UE_LOG(LogLagina,Log,TEXT("Arrived at %s"),*Destination);return;
        }
        Offset=Route[RouteAt]-Player->GetActorLocation(); Offset.Z=0;
    }
    const float Now=GetWorld()->GetTimeSeconds();
    if(FVector::Dist2D(LastProgressLocation,Player->GetActorLocation())>70) {LastProgressLocation=Player->GetActorLocation();LastProgressTime=Now;}
    if(Now-LastProgressTime>4) {FinishVoiceMotion(false,TEXT("blocked"));Status=TEXT("Path obstructed. Use WASD to step clear, then try again.");UE_LOG(LogLagina,Warning,TEXT("Navigation stalled"));return;}
    Player->AddMovementInput(Offset.GetSafeNormal());
    FRotator Aim=PC->GetControlRotation(); Aim.Yaw=Offset.Rotation().Yaw; Aim.Pitch=bFirstPerson?0:-8;
    if(!bTurningView && VoiceTurnRate.IsNearlyZero() && !bMouseLook)
        PC->SetControlRotation(FMath::RInterpTo(PC->GetControlRotation(),Aim,DeltaSeconds,2.5));
}

void ALaginaHUD::DrawHUD()
{
    Super::DrawHUD(); if(!Canvas) return;
    const auto* S=Sanctuary(GetWorld()); if(!S || !S->bShowMap) return;
    const float W=Canvas->SizeX, H=Canvas->SizeY;
    DrawRect(FLinearColor(.025,.045,.04,.84),22,22,380,88);
    DrawText(TEXT("LAGINA"),FColor(235,222,188),40,32,GEngine->GetLargeFont(),1.15);
    DrawText(TEXT("Sanctuary of Hecate"),FColor::White,41,64,GEngine->GetMediumFont(),.95);
    DrawText(TEXT("Early Imperial period · reconstruction study"),FColor(185,198,181),41,88,GEngine->GetSmallFont(),.85);
    DrawRect(FLinearColor(.025,.045,.04,.86),22,H-105,W-44,83);
    DrawText(S->Status,FColor(245,234,207),38,H-95,GEngine->GetMediumFont(),.85);
    DrawText(S->VoiceStatus,FColor(167,207,177),38,H-68,GEngine->GetSmallFont(),.90);
    DrawText(S->Transcript.IsEmpty()?TEXT("WASD Walk   V View   T Tour/Pause   N Next stop   F Follow   E Chat   Esc Pointer   H Hide interface"):TEXT("Heard: ")+S->Transcript,
        FColor(207,212,207),38,H-44,GEngine->GetSmallFont(),.90);
    if(S->bShowMap)
    {
        const float X=W-282;
        DrawRect(FLinearColor(.025,.045,.04,.84),X,22,260,254);
        DrawText(TEXT("EXPLORE"),FColor(235,222,188),X+16,36,GEngine->GetMediumFont(),.9);
        for(int32 I=0; I<S->Landmarks.Num(); ++I)
            DrawText(FString::Printf(TEXT("%d   %s"),I+1,*S->Landmarks[I].Name),FColor(222,226,215),X+16,66+I*23,GEngine->GetSmallFont(),.95);
        DrawText(TEXT("Try: “Take me to the altar”"),FColor(167,207,177),X+16,252,GEngine->GetSmallFont(),.8);
    }
}
