// SPDX-License-Identifier: BSD-2-Clause
#include "LaginaCeremony.h"
#include "LaginaSanctuary.h"
#include "LaginaGuideCharacter.h"
#include "LaginaPopulation.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "ProceduralMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "NavigationSystem.h"
#include "NavigationPath.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "HAL/FileManager.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
UStaticMeshComponent* PropMesh(AActor* Owner,USceneComponent* Root,const TCHAR* Name)
{
    auto* Mesh=NewObject<UStaticMeshComponent>(Owner);Mesh->SetupAttachment(Root);
    Mesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,*FString::Printf(TEXT("/Game/Lagina/Ceremony/%s.%s"),Name,Name)));
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);Mesh->SetCanEverAffectNavigation(false);Mesh->RegisterComponent();return Mesh;
}
bool Ground(UWorld* W,FVector At,FVector& Out)
{
    auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(W);FNavLocation P;
    if(!Nav || !Nav->ProjectPointToNavigation(At,P,FVector(130,130,400)))return false;
    Out=P.Location;return FVector::Dist2D(At,Out)<140;
}
}

ALaginaCeremonialProp::ALaginaCeremonialProp()
{
    PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.TickGroup=TG_PostUpdateWork;
    PropRoot=CreateDefaultSubobject<USceneComponent>(TEXT("CarriedProp"));SetRootComponent(PropRoot);
}
void ALaginaCeremonialProp::Initialize(ARoomCharacter* Person,bool bTorch,int32 Seed)
{
    Bearer=Person;Phase=Seed*2.39996f;AddTickPrerequisiteComponent(Person->GetMesh());
    PropMesh(this,PropRoot,bTorch?TEXT("SM_ProcessionTorch"):TEXT("SM_ProcessionKey"));
    if(!bTorch)return;
    Flame=NewObject<UProceduralMeshComponent>(this);Flame->SetupAttachment(PropRoot);Flame->SetRelativeLocation(FVector(0,0,64));
    Flame->SetCollisionEnabled(ECollisionEnabled::NoCollision);Flame->SetCanEverAffectNavigation(false);Flame->SetCastShadow(false);
    Flame->CreateMeshSection_LinearColor(0,{{0,-15,0},{0,15,0},{0,15,48},{0,-15,48}},{0,1,2,0,2,3},{},{{0,1},{1,1},{1,0},{0,0}},{},{},false);
    auto* Mat=UMaterialInstanceDynamic::Create(LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Lagina/Lighting/M_TorchFlame.M_TorchFlame")),this);
    Mat->SetScalarParameterValue(TEXT("Seed"),Phase);Flame->SetMaterial(0,Mat);Flame->RegisterComponent();
    Light=NewObject<UPointLightComponent>(this);Light->SetupAttachment(PropRoot);Light->SetRelativeLocation(FVector(0,0,80));
    Light->SetIntensityUnits(ELightUnits::Lumens);Light->SetIntensity(190);Light->SetLightColor(FLinearColor(1,.62,.36));
    Light->SetAttenuationRadius(700);Light->SetSourceRadius(6);Light->SetSoftSourceRadius(12);Light->SetCastShadows(true);
    Light->MaxDrawDistance=2300;Light->MaxDistanceFadeRange=500;Light->RegisterComponent();
}
void ALaginaCeremonialProp::Tick(float Dt)
{
    Super::Tick(Dt);if(!Bearer.IsValid()){Destroy();return;}
    auto* Person=Bearer.Get();const FVector Hand=Person->GetMesh()->GetSocketLocation(TEXT("hand_r"));
    // Keep the staff vertical in the curled palm; animation owns its position.
    SetActorLocation(Hand+Person->GetActorForwardVector()*4);
    SetActorRotation(FRotator(2,Person->GetActorRotation().Yaw,2));
    if(Flame)
    {
        FVector Eye;FRotator R;UGameplayStatics::GetPlayerController(this,0)->GetPlayerViewPoint(Eye,R);
        Flame->SetWorldRotation(FRotator(0,(Eye-Flame->GetComponentLocation()).Rotation().Yaw,0));
        const float T=GetWorld()->GetTimeSeconds();Light->SetIntensity(190*(.94+.045*FMath::Sin(T*9+Phase)+.035*FMath::Sin(T*17+Phase)));
    }
}

ULaginaCeremony::ULaginaCeremony(){PrimaryComponentTick.bCanEverTick=true;}
void ULaginaCeremony::BeginPlay()
{
    Super::BeginPlay();SaveFile=FPaths::ProjectSavedDir()/TEXT("LaginaPlacedPomegranates.json");
    if(!FParse::Param(FCommandLine::Get(),TEXT("LaginaNoPlacedObjects")))LoadFruit();
    bAutoStart=FParse::Param(FCommandLine::Get(),TEXT("LaginaProcession"));
}
void ULaginaCeremony::ClearProcession()
{
    for(auto A:CeremonyActors)if(IsValid(A))A->Destroy();CeremonyActors.Reset();Members.Reset();Phase=TEXT("idle");
}
void ULaginaCeremony::EndPlay(const EEndPlayReason::Type Reason)
{ClearProcession();for(auto A:Fruit)if(IsValid(A))A->Destroy();Super::EndPlay(Reason);}

bool ULaginaCeremony::Start()
{
    if(UNavigationSystemV1::IsNavigationBeingBuilt(this))return false;
    // This is the sanctuary arrival only, not a reconstruction of the entire road to the city.
    const TArray<FVector> Way={{5750,4900,275},{5750,3520,0},{4650,2100,0},{3500,200,0},{3400,-600,0}};
    TArray<FLaginaProcessionMember> Prepared;TArray<FVector> Starts;
    // Validate every route before creating the cast. A blocked route cannot leave a partial ceremony.
    for(int32 I=0;I<11;++I)
    {
        const int32 Row=(I+1)/2;FVector From;
        const float Side=I==0?0:(I%2?-65:65);
        if(!Ground(GetWorld(),FVector(5750+Side,5140+Row*175,250),From))return false;
        Starts.Add(From);FLaginaProcessionMember M;M.Delay=Row*.9f;
        TArray<FVector> Stops=Way;
        for(int32 J=0;J<Stops.Num();++J)Stops[J]+=J<2?FVector(Side,0,0):FVector(0,Side,0);
        Stops.Add(FVector(1850+Row*145,Side*1.7,0));
        for(FVector Stop:Stops)
        {
            FVector To;if(!Ground(GetWorld(),Stop,To))return false;
            auto* Path=UNavigationSystemV1::FindPathToLocationSynchronously(this,From,To);
            if(!Path || !Path->IsValid() || Path->IsPartial())return false;
            for(const auto& P:Path->PathPoints)if(M.Path.IsEmpty() || FVector::DistSquared(M.Path.Last(),P)>1)M.Path.Add(P);
            From=To;
        }
        Prepared.Add(M);
    }
    ClearProcession();Members=MoveTemp(Prepared);
    auto* S=Cast<ALaginaSanctuary>(GetOwner());S->SetNightMode(true);
    const TCHAR* Looks[]={TEXT("RobedMan"),TEXT("VisitorWoman"),TEXT("ElderMan"),TEXT("Attendant"),TEXT("RobedMan"),TEXT("VisitorWoman"),TEXT("ElderMan"),TEXT("RobedMan"),TEXT("Attendant"),TEXT("VisitorWoman")};
    const FLinearColor Linen[]={FLinearColor(.78,.72,.59),FLinearColor(.58,.48,.32),FLinearColor(.72,.69,.58),FLinearColor(.39,.22,.12)};
    const FLinearColor Mantles[]={FLinearColor(.19,.026,.035),FLinearColor(.06,.105,.12),FLinearColor(.28,.15,.05),FLinearColor(.21,.12,.24)};
    for(int32 I=0;I<Members.Num();++I)
    {
        FTransform Transform(FRotator(0,-90,0),Starts[I]+FVector(0,0,96));ARoomCharacter* Person;
        if(I==0)
        {
            auto* Hero=GetWorld()->SpawnActorDeferred<ALaginaGuideCharacter>(ALaginaGuideCharacter::StaticClass(),Transform,GetOwner(),nullptr,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
            Hero->bCeremonialAppearance=true;Person=Hero;
        }
        else
        {
            auto* Visitor=GetWorld()->SpawnActorDeferred<ALaginaVisitor>(ALaginaVisitor::StaticClass(),Transform,GetOwner(),nullptr,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
            Visitor->Appearance=Looks[I-1];Visitor->Cloth=Linen[I%4];Visitor->Trim=Mantles[I%4];Visitor->bProcessionControlled=true;Person=Visitor;
        }
        FRoomCast Cast;Cast.Id=FString::Printf(TEXT("procession_%d"),I);Cast.Name=I==0?TEXT("Key-bearer"):TEXT("Procession participant");
        Person->Setup(Cast,nullptr);UGameplayStatics::FinishSpawningActor(Person,Transform);Person->SetIntent(ERoomIntent::Wait);
        Person->SetActorTickInterval(0);Person->GetCharacterMovement()->SetComponentTickInterval(0);
        Person->GetMesh()->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        Person->GetMesh()->bEnableUpdateRateOptimizations=false;
        Person->GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Pawn,ECR_Ignore);
        Person->GetCapsuleComponent()->SetCanEverAffectNavigation(false);
        auto* Move=Person->GetCharacterMovement();Move->MaxWalkSpeed=105;Move->MaxAcceleration=240;Move->BrakingDecelerationWalking=320;
        Move->bUseRVOAvoidance=true;Move->AvoidanceConsiderationRadius=180;Move->RotationRate=FRotator(0,150,0);
        Members[I].Person=Person;CeremonyActors.Add(Person);
        if(I==0 || I==1 || I==2 || I==5 || I==8 || I==9)
        {
            Person->SetCeremonialCarry(true);
            auto* Prop=GetWorld()->SpawnActor<ALaginaCeremonialProp>();Prop->Initialize(Person,I!=0,I);CeremonyActors.Add(Prop);
        }
    }
    Phase=TEXT("walking");UE_LOG(LogTemp,Display,TEXT("Lagina procession started: 11 participants, key-bearer and 5 carried torches"));return true;
}
bool ULaginaCeremony::Procession(const FString& Mode)
{
    if(Mode==TEXT("stop")){bAutoStart=false;ClearProcession();return true;}
    if(Mode==TEXT("start"))return Phase==TEXT("idle") || Phase==TEXT("assembled")?Start():true;
    if(Mode==TEXT("pause") && Phase==TEXT("walking"))
    {Phase=TEXT("paused");for(auto& M:Members)if(M.Person.IsValid())M.Person->GetCharacterMovement()->StopMovementImmediately();return true;}
    if(Mode==TEXT("resume") && (Phase==TEXT("paused") || Phase==TEXT("blocked")))
    {Phase=TEXT("walking");for(auto& M:Members)M.Blocked=0;return true;}
    return (Mode==TEXT("pause") && Phase==TEXT("paused")) || (Mode==TEXT("resume") && Phase==TEXT("walking"));
}
void ULaginaCeremony::TickComponent(float Dt,ELevelTick Tick,FActorComponentTickFunction* Fn)
{
    Super::TickComponent(Dt,Tick,Fn);const double Now=GetWorld()->GetTimeSeconds();
    if(bAutoStart && Now>8 && Now>=RetryAt){if(Start())bAutoStart=false;else RetryAt=Now+3;}
    if(Phase!=TEXT("walking"))return;
    int32 Arrived=0;auto* Player=UGameplayStatics::GetPlayerPawn(this,0);
    for(auto& M:Members)
    {
        if(!M.Person.IsValid())continue;auto* P=M.Person.Get();
        if(M.bArrived){++Arrived;continue;}if(M.Delay>0){M.Delay-=Dt;continue;}
        FVector To=M.Path[M.Next]-P->GetActorLocation();To.Z=0;
        if(To.Size()<48)
        {
            if(++M.Next>=M.Path.Num()){M.bArrived=true;P->GetCharacterMovement()->StopMovementImmediately();++Arrived;UE_LOG(LogTemp,Display,TEXT("Procession arrival: %s"),*P->GetId());continue;}
            To=M.Path[M.Next]-P->GetActorLocation();To.Z=0;
        }
        if(Player)
        {
            FVector Ahead=Player->GetActorLocation()-P->GetActorLocation();Ahead.Z=0;
            if(Ahead.Size()<160 && FVector::DotProduct(Ahead.GetSafeNormal(),To.GetSafeNormal())>.15)
            {
                const FVector Forward=To.GetSafeNormal(),Right(-Forward.Y,Forward.X,0);
                const float Side=FVector::DotProduct(Ahead,Right)>=0?-1.f:1.f;
                const FVector Around=(Forward+Right*Side*1.8f).GetSafeNormal();FVector Safe;
                if(Ground(GetWorld(),P->GetActorLocation()+Around*85,Safe) && FVector::Dist2D(Safe,P->GetActorLocation()+Around*85)<25)
                    P->AddMovementInput(Around);
                M.Blocked=0;continue;
            }
        }
        P->AddMovementInput(To.GetSafeNormal());M.Blocked=P->GetVelocity().Size2D()<5?M.Blocked+Dt:0;
        if(M.Blocked>10){Phase=TEXT("blocked");UE_LOG(LogTemp,Warning,TEXT("Procession paused at obstruction; resume after clearing path"));break;}
    }
    if(Arrived==Members.Num())Phase=TEXT("assembled");
}

AActor* ULaginaCeremony::SpawnFruit(const FTransform& T,int32 Batch)
{
    auto* A=GetWorld()->SpawnActor<AActor>();auto* Root=NewObject<USceneComponent>(A);A->SetRootComponent(Root);Root->RegisterComponent();
    auto* Mesh=PropMesh(A,Root,TEXT("SM_Pomegranate"));if(!Mesh->GetStaticMesh()){A->Destroy();return nullptr;}
    Mesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);Mesh->SetCollisionResponseToAllChannels(ECR_Ignore);Mesh->SetCollisionResponseToChannel(ECC_Visibility,ECR_Block);
    A->SetActorTransform(T);A->Tags.Add(TEXT("VisitorPomegranate"));Fruit.Add(A);FruitBatches.Add(Batch);return A;
}
bool ULaginaCeremony::PlaceFruit(const FString& Where,int32 Count)
{
    if(Count<1 || Count>12 || Fruit.Num()+Count>96)return false;
    auto* PC=UGameplayStatics::GetPlayerController(this,0);APawn* Pawn=PC?PC->GetPawn():nullptr;if(!Pawn)return false;
    FVector Begin,End;FRotator View;PC->GetPlayerViewPoint(Begin,View);
    if(Where==TEXT("there"))End=Begin+View.Vector()*1500;
    else
    {
        FVector At;
        if(Where==TEXT("here"))At=Pawn->GetActorLocation()+FVector(View.Vector().X,View.Vector().Y,0).GetSafeNormal()*85;
        else if(Where==TEXT("altar"))At=FVector(4835,-936,450);
        else if(Where==TEXT("temple"))At=FVector(620,180,400);
        else if(Where==TEXT("entrance"))At=FVector(5500,4550,500);
        else return false;
        Begin=At+FVector(0,0,300);End=At-FVector(0,0,1000);
    }
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LaginaFruitPlacement),true,Pawn);
    for(auto A:Fruit)Q.AddIgnoredActor(A);for(auto A:CeremonyActors)Q.AddIgnoredActor(A);
    FHitResult Hit;if(!GetWorld()->LineTraceSingleByChannel(Hit,Begin,End,ECC_Visibility,Q) || Hit.ImpactNormal.Z<.85 || Cast<ACharacter>(Hit.GetActor()))return false;
    // All fruit footprints must rest on a nearly level surface. No floating fruit at a table edge.
    TArray<FTransform> Placements;const int32 Batch=NextBatch;
    FRandomStream Random(Batch*731+42);
    for(int32 I=0;I<Count;++I)
    {
        const float A=I*2.39996f,R=I?12*FMath::Sqrt(float(I)):0;
        FVector At=Hit.ImpactPoint+FVector(FMath::Cos(A)*R,FMath::Sin(A)*R,0);
        FHitResult Floor;if(!GetWorld()->LineTraceSingleByChannel(Floor,At+FVector(0,0,20),At-FVector(0,0,20),ECC_Visibility,Q) || Floor.ImpactNormal.Z<.85 || Cast<ACharacter>(Floor.GetActor()))return false;
        for(FVector Edge:{FVector(5,0,0),FVector(-5,0,0),FVector(0,5,0),FVector(0,-5,0)})
        {FHitResult E;if(!GetWorld()->LineTraceSingleByChannel(E,Floor.ImpactPoint+Edge+FVector(0,0,10),Floor.ImpactPoint+Edge-FVector(0,0,5),ECC_Visibility,Q))return false;}
        const float Size=Random.FRandRange(.9,1.10);Placements.Add(FTransform(FRotator(0,Random.FRandRange(0,360),0),Floor.ImpactPoint+FVector(0,0,.05),FVector(Size)));
    }
    const int32 Before=Fruit.Num();
    for(const auto& T:Placements)if(!SpawnFruit(T,Batch))
    {while(Fruit.Num()>Before){Fruit.Last()->Destroy();Fruit.Pop();FruitBatches.Pop();}return false;}
    if(!SaveFruit()){while(Fruit.Num()>Before){Fruit.Last()->Destroy();Fruit.Pop();FruitBatches.Pop();}return false;}
    ++NextBatch;UE_LOG(LogTemp,Display,TEXT("Placed %d pomegranates (%s); saved %d total"),Count,*Where,Fruit.Num());return true;
}
bool ULaginaCeremony::UndoFruit()
{
    if(Fruit.IsEmpty())return false;
    const int32 Batch=FruitBatches.Last();TArray<FTransform> Removed;
    while(!Fruit.IsEmpty() && FruitBatches.Last()==Batch){Removed.Add(Fruit.Last()->GetActorTransform());Fruit.Last()->Destroy();Fruit.Pop();FruitBatches.Pop();}
    if(SaveFruit())return true;
    for(int32 I=Removed.Num()-1;I>=0;--I)SpawnFruit(Removed[I],Batch);return false;
}
bool ULaginaCeremony::SaveFruit() const
{
    auto Data=MakeShared<FJsonObject>();Data->SetNumberField(TEXT("version"),1);TArray<TSharedPtr<FJsonValue>> Rows;
    for(int32 I=0;I<Fruit.Num();++I)
    {
        auto R=MakeShared<FJsonObject>();const FVector P=Fruit[I]->GetActorLocation();
        R->SetNumberField(TEXT("x"),P.X);R->SetNumberField(TEXT("y"),P.Y);R->SetNumberField(TEXT("z"),P.Z);
        R->SetNumberField(TEXT("yaw"),Fruit[I]->GetActorRotation().Yaw);R->SetNumberField(TEXT("size"),Fruit[I]->GetActorScale3D().X);R->SetNumberField(TEXT("batch"),FruitBatches[I]);
        Rows.Add(MakeShared<FJsonValueObject>(R));
    }
    Data->SetArrayField(TEXT("fruit"),Rows);FString Text;FJsonSerializer::Serialize(Data,TJsonWriterFactory<>::Create(&Text));
    const FString Temp=SaveFile+TEXT(".tmp");return FFileHelper::SaveStringToFile(Text,*Temp) && IFileManager::Get().Move(*SaveFile,*Temp,true,true);
}
bool ULaginaCeremony::LoadFruit()
{
    FString Text;if(!FFileHelper::LoadFileToString(Text,*SaveFile))return false;TSharedPtr<FJsonObject> D;
    const TArray<TSharedPtr<FJsonValue>>* Rows=nullptr;double Version=0;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),D) || !D || !D->TryGetNumberField(TEXT("version"),Version) || Version!=1 || !D->TryGetArrayField(TEXT("fruit"),Rows) || Rows->Num()>96)return false;
    TArray<FTransform> Valid;TArray<int32> Batches;
    for(const auto& V:*Rows)
    {
        if(!V || V->Type!=EJson::Object)return false;const auto O=V->AsObject();double X,Y,Z,Yaw,Size,Batch;
        if(!O->TryGetNumberField(TEXT("x"),X) || !O->TryGetNumberField(TEXT("y"),Y) || !O->TryGetNumberField(TEXT("z"),Z) || !O->TryGetNumberField(TEXT("yaw"),Yaw) || !O->TryGetNumberField(TEXT("size"),Size) || !O->TryGetNumberField(TEXT("batch"),Batch))return false;
        if(!FMath::IsFinite(X+Y+Z+Yaw+Size+Batch) || FMath::Abs(X)>15000 || FMath::Abs(Y)>15000 || Z< -500 || Z>2500 || Size<.8 || Size>1.2 || Batch<0 || Batch>1000000 || FMath::FloorToDouble(Batch)!=Batch)return false;
        Valid.Add(FTransform(FRotator(0,Yaw,0),FVector(X,Y,Z),FVector(Size)));Batches.Add(Batch);
    }
    for(auto A:Fruit)if(IsValid(A))A->Destroy();Fruit.Reset();FruitBatches.Reset();NextBatch=0;
    for(int32 I=0;I<Valid.Num();++I){if(!SpawnFruit(Valid[I],Batches[I]))return false;NextBatch=FMath::Max(NextBatch,Batches[I]+1);}return true;
}
TSharedPtr<FJsonObject> ULaginaCeremony::State() const
{
    auto D=MakeShared<FJsonObject>();D->SetStringField(TEXT("procession"),Phase);D->SetNumberField(TEXT("participants"),Members.Num());D->SetNumberField(TEXT("pomegranates"),Fruit.Num());
    D->SetStringField(TEXT("evidence"),TEXT("Key procession attested; night, torch arrangement, costumes and route within the sanctuary are interpretive. Pomegranates are visitor placements, not an attested Lagina offering."));return D;
}
