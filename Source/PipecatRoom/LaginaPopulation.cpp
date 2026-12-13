// SPDX-License-Identifier: BSD-2-Clause
#include "LaginaPopulation.h"
#include "RoomCharacterAnim.h"
#include "Animation/BlendSpace.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMeshActor.h"
#include "NavigationSystem.h"
#include "ProceduralMeshComponent.h"
#include "NavigationPath.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
FVector Point(const TArray<TSharedPtr<FJsonValue>>& A)
{ return FVector(A[0]->AsNumber(),A[1]->AsNumber(),A[2]->AsNumber())*100; }
FLinearColor Color(const TArray<TSharedPtr<FJsonValue>>& A)
{ return FLinearColor(A[0]->AsNumber(),A[1]->AsNumber(),A[2]->AsNumber()); }
bool Ground(UWorld* World,const FVector& P,FVector& Result)
{
    auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(World);FNavLocation Projected;
    if(!Nav || !Nav->ProjectPointToNavigation(P,Projected,FVector(140,140,320))) return false;
    Result=Projected.Location;return FVector::Dist2D(P,Result)<150;
}
bool Route(AActor* Actor,const FVector& Goal,TArray<FVector>& Path)
{
    const auto* P=UNavigationSystemV1::FindPathToLocationSynchronously(Actor,Actor->GetActorLocation(),Goal);
    if(!P || !P->IsValid() || P->IsPartial() || P->PathPoints.Num()<2) return false;
    Path=P->PathPoints;return true;
}
}

void ALaginaVisitor::BeginPlay()
{
    Super::BeginPlay();
    Random.Initialize(GetTypeHash(GetId()));
    InitialLocation=GetActorLocation();
    auto* Mesh=GetMesh();
    const FString Asset=bProcessionControlled?FString::Printf(TEXT("/Game/Lagina/Ceremony/People/SK_Ceremony%s.SK_Ceremony%s"),*Appearance,*Appearance):
        FString::Printf(TEXT("/Game/Lagina/Population/%s/SK_%s.SK_%s"),*Appearance,*Appearance,*Appearance);
    if(auto* Human=LoadObject<USkeletalMesh>(nullptr,*Asset))
    {
        Mesh->SetSkeletalMeshAsset(Human);Mesh->EmptyOverrideMaterials();Mesh->InitAnim(true);
        if(auto* Anim=Cast<URoomCharacterAnim>(Mesh->GetAnimInstance()))
        {
            Anim->SetAnimationAsset(LoadObject<UBlendSpace>(nullptr,TEXT("/Game/Characters/Mannequins/Anims/Unarmed/BS_Idle_Walk_Run.BS_Idle_Walk_Run")),true,1.f);
            Anim->SetPlaying(true);Anim->SetPosition(Random.FRandRange(0,3),false);
        }
        for(int32 I=0;I<Mesh->GetNumMaterials();++I)
            if(auto* Base=Mesh->GetMaterial(I);Base && (Base->GetName().Contains(TEXT("Linen")) || Base->GetName().Contains(TEXT("Mantle"))))
            {
                auto* Dye=Mesh->CreateDynamicMaterialInstance(I);const bool bMantle=Base->GetName().Contains(TEXT("Mantle"));
                Dye->SetVectorParameterValue(TEXT("ClothColor"),bMantle?Trim:Cloth);
                Dye->SetVectorParameterValue(TEXT("TrimColor"),bMantle?Trim*.55f:Trim);
            }
        bAppearance=true;
    }
    if(auto* Aura=FindComponentByClass<UPointLightComponent>()) Aura->SetVisibility(false);
    GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Pawn,ECR_Ignore);
    GetCapsuleComponent()->SetCanEverAffectNavigation(false);
    Mesh->SetCanEverAffectNavigation(false);
    Mesh->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    Mesh->bEnableUpdateRateOptimizations=true;
    GetCharacterMovement()->MaxWalkSpeed=WalkSpeed;
    GetCharacterMovement()->bUseRVOAvoidance=true;
    SetActorTickInterval(1.f/30);GetCharacterMovement()->SetComponentTickInterval(1.f/30);
    SetIntent(ERoomIntent::Wait);
    // A private attention point prevents every background visitor staring at the user.
    Focus=GetWorld()->SpawnActor<AActor>();
    auto* Root=NewObject<USceneComponent>(Focus);Focus->SetRootComponent(Root);Root->RegisterComponent();
    Focus->SetOwner(this);Focus->SetActorLocation(GetActorLocation()+GetActorForwardVector()*250+FVector(0,0,65));
    TalkTo(Focus);LookAt(Focus,3600);
    Pause=Random.FRandRange(1,PauseSeconds);GestureIn=Random.FRandRange(2,9);BlinkIn=Random.FRandRange(1,5);
}
void ALaginaVisitor::EndPlay(const EEndPlayReason::Type Reason)
{
    if(IsValid(Focus))Focus->Destroy();
    Super::EndPlay(Reason);
}
void ALaginaVisitor::SetCompanion(AActor* Other)
{ Companion=Other;if(Other){TalkTo(Other);LookAt(Other,3600);} }

void ALaginaVisitor::SetConversation(AActor* Visitor)
{
    ConversationPartner=Visitor;GetCharacterMovement()->StopMovementImmediately();
    SetThinking(false);SetHearsPlayer(false);SetListening(nullptr);
    if(Visitor)
    {TalkTo(Visitor);LookAt(Visitor,3600);Gesture(ERoomGesture::Nod,.35f);}
    else
    {
        SetConversationVoice(0,false);Pause=FMath::Max(Pause,2.f);
        AActor* Other=Companion.IsValid()?Companion.Get():Focus.Get();TalkTo(Other);LookAt(Other,3600);
    }
}
void ALaginaVisitor::SetConversationVoice(float Level,bool bSpeaking)
{ConversationLevel=Level;bConversationSpeaking=bSpeaking;SetVoiceLevel(Level);}

void ALaginaVisitor::Tick(float Dt)
{
    Super::Tick(Dt);
    BlinkIn-=Dt;
    if(BlinkIn<=0 && BlinkTime<0){BlinkTime=0;BlinkIn=Random.FRandRange(3,7);}
    float Blink=0;
    if(BlinkTime>=0){BlinkTime+=Dt;Blink=FMath::Sin(FMath::Clamp(BlinkTime/.18f,0.f,1.f)*PI);if(BlinkTime>.18f)BlinkTime=-1;}
    GetMesh()->SetMorphTarget(TEXT("eyeBlinkLeft"),Blink);GetMesh()->SetMorphTarget(TEXT("eyeBlinkRight"),Blink);
    Jaw=FMath::FInterpTo(Jaw,bConversationSpeaking?FMath::Clamp(ConversationLevel*2.4f,0.f,.5f):0.f,Dt,22.f);
    GetMesh()->SetMorphTarget(TEXT("jawOpen"),Jaw);
    if(bProcessionControlled)
    {Focus->SetActorLocation(GetActorLocation()+GetActorForwardVector()*1000+FVector(0,0,65));return;}
    if(ConversationPartner.IsValid())
    {
        GetCharacterMovement()->StopMovementImmediately();
        const FVector To=ConversationPartner->GetActorLocation()-GetActorLocation();
        SetActorRotation(FMath::RInterpTo(GetActorRotation(),FRotator(0,To.Rotation().Yaw,0),Dt,3));
        return; // Keep the existing path and next stop for when the visitor leaves.
    }
    if(Path.IsEmpty())
    {
        Pause-=Dt;GestureIn-=Dt;
        if(GestureIn<=0)
        {
            const ERoomGesture Gestures[]={ERoomGesture::Nod,ERoomGesture::Offer,ERoomGesture::Shrug,ERoomGesture::Point};
            Gesture(Gestures[Random.RandRange(0,3)],Random.FRandRange(.18f,.40f));GestureIn=Random.FRandRange(7,17);
        }
        if(Pause<=0 && Stops.Num()>1)
        {
            const int32 Next=(StopIndex+1)%Stops.Num();
            if(Route(this,Stops[Next],Path)) {StopIndex=Next;PathIndex=1;Stuck=0;}
            else Pause=8; // Keep this pending leg; never walk directly through a wall.
        }
        return;
    }
    FVector To=Path[PathIndex]-GetActorLocation();To.Z=0;
    if(To.Size()<45)
    {
        if(++PathIndex>=Path.Num())
        {
            Path.Reset();Pause=PauseSeconds+Random.FRandRange(0,5);++CompletedWalks;
            Focus->SetActorLocation(GetActorLocation()+GetActorForwardVector()*250+FVector(0,0,65));return;
        }
        To=Path[PathIndex]-GetActorLocation();To.Z=0;
    }
    // Yield to the visitor instead of shoving them or blocking Thaleia's route.
    auto* Player=UGameplayStatics::GetPlayerPawn(this,0);
    if(Player)
    {
        FVector Ahead=Player->GetActorLocation()-GetActorLocation();Ahead.Z=0;
        if(Ahead.Size()<140 && FVector::DotProduct(Ahead.GetSafeNormal(),To.GetSafeNormal())>.25f) return;
    }
    GetCharacterMovement()->MaxWalkSpeed=WalkSpeed;AddMovementInput(To.GetSafeNormal(),1);
    Stuck=GetVelocity().Size2D()<5 ? Stuck+Dt : 0;
    if(Stuck>5){Path.Reset();StopIndex=(StopIndex+Stops.Num()-1)%Stops.Num();Pause=4;Stuck=0;}
}

ALaginaGoat::ALaginaGoat()
{
    PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.TickInterval=1.f/30;
    Body=CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Goat"));SetRootComponent(Body);
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);Body->SetCanEverAffectNavigation(false);
    Body->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
    Body->bEnableUpdateRateOptimizations=true;
}
void ALaginaGoat::BeginPlay()
{
    Super::BeginPlay();Random.Initialize(FMath::RoundToInt(Phase*1000)+32);Pause=4+Phase*3;
    Body->SetSkeletalMeshAsset(LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Lagina/Population/Goat/SK_Goat.SK_Goat")));
    Browse=LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Lagina/Population/Goat/Goat_Browse.Goat_Browse"));
    Walk=LoadObject<UAnimSequence>(nullptr,TEXT("/Game/Lagina/Population/Goat/Goat_Walk.Goat_Walk"));
    Body->PlayAnimation(Browse,true);Body->SetPosition(Phase,false);
    Body->SetWorldScale3D(FVector(Size));
    for(int32 I=0;I<Body->GetNumMaterials();++I)
        if(auto* M=Body->GetMaterial(I);M && M->GetName().Contains(TEXT("Coat")))
            Body->CreateDynamicMaterialInstance(I)->SetVectorParameterValue(TEXT("CoatColor"),Coat);
}
void ALaginaGoat::Tick(float Dt)
{
    Super::Tick(Dt);
    if(!bWalking)
    {
        Pause-=Dt;
        if(Pause<=0 && Stops.Num()>1)
        {
            const int32 Next=(StopIndex+1)%Stops.Num();
            if(Route(this,Stops[Next],Path)) {StopIndex=Next;PathIndex=1;bWalking=true;Body->PlayAnimation(Walk,true);Body->SetPlayRate(.85f);}
            else Pause=7;
        }
        return;
    }
    FVector To=Path[PathIndex]-GetActorLocation();To.Z=0;
    if(To.Size()<16)
    {
        if(++PathIndex>=Path.Num())
        { bWalking=false;++CompletedWalks;Pause=Random.FRandRange(9,18);Body->PlayAnimation(Browse,true);Body->SetPlayRate(1);return; }
        To=Path[PathIndex]-GetActorLocation();To.Z=0;
    }
    const FVector Step=GetActorLocation()+To.GetSafeNormal()*FMath::Min(To.Size(),Dt*24.f);
    // Ground trace follows the actual slope, not an assumed flat plane.
    FHitResult Hit;FCollisionQueryParams Query(SCENE_QUERY_STAT(LaginaGoatGround),false,this);
    FVector P=Step;
    if(GetWorld()->LineTraceSingleByChannel(Hit,Step+FVector(0,0,150),Step-FVector(0,0,250),ECC_WorldStatic,Query)) P.Z=Hit.ImpactPoint.Z+1;
    SetActorLocation(P);
    // FBX mesh's forward axis is +Y, as with the human character assets.
    const FRotator Want(0,To.Rotation().Yaw-90,0);
    SetActorRotation(FMath::RInterpTo(GetActorRotation(),Want,Dt,4));
}

ALaginaPopulation::ALaginaPopulation()
{
    PrimaryActorTick.bCanEverTick=true;PrimaryActorTick.TickInterval=.5f;
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("PopulationRoot")));
}
void ALaginaPopulation::Tick(float Dt)
{
    Super::Tick(Dt);
    if(!bReady && GetWorld()->GetTimeSeconds()>4 && !UNavigationSystemV1::IsNavigationBeingBuilt(this)) Populate();
    if(!bReady)return;
    const auto* Player=UGameplayStatics::GetPlayerPawn(this,0);
    if(!Player)return;
    for(auto Person:People)
    {
        const float Interval=FVector::DistSquared(Person->GetActorLocation(),Player->GetActorLocation())>FMath::Square(6000.f) ? .1f : 1.f/30;
        Person->SetActorTickInterval(Interval);Person->GetCharacterMovement()->SetComponentTickInterval(Interval);
    }
}
void ALaginaPopulation::Populate()
{
    FString Text;TSharedPtr<FJsonObject> Config;
    if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectConfigDir()/TEXT("LaginaPopulation.json"))) ||
       !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Config))
    {UE_LOG(LogTemp,Error,TEXT("Cannot load LaginaPopulation.json"));SetActorTickEnabled(false);return;}
    // Do not partially populate while Recast is still unavailable.
    FVector Ready;
    if(!Ground(GetWorld(),Point(Config->GetArrayField(TEXT("people"))[0]->AsObject()->GetArrayField(TEXT("route"))[0]->AsArray()),Ready))return;
    bReady=true;
    TSharedPtr<FJsonObject> Conversations;FString ConversationJson;
    FFileHelper::LoadFileToString(ConversationJson,*(FPaths::ProjectConfigDir()/TEXT("LaginaEncounters.json")));
    FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(ConversationJson),Conversations);
    TMap<FString,ALaginaVisitor*> Named;
    for(const auto& Row:Config->GetArrayField(TEXT("people")))
    {
        const auto O=Row->AsObject();TArray<FVector> Stops;
        for(const auto& P:O->GetArrayField(TEXT("route")))
        {
            FVector G;if(Ground(GetWorld(),Point(P->AsArray()),G))Stops.Add(G);
            else UE_LOG(LogTemp,Error,TEXT("Population route not on navigation: %s"),*O->GetStringField(TEXT("id")));
        }
        if(Stops.IsEmpty())continue;
        const float Height=O->GetNumberField(TEXT("height"));
        FTransform At(FRotator(0,O->GetNumberField(TEXT("yaw")),0),Stops[0]+FVector(0,0,90*Height+3));
        auto* Person=GetWorld()->SpawnActorDeferred<ALaginaVisitor>(ALaginaVisitor::StaticClass(),At,this,nullptr,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
        FRoomCast Cast;Cast.Id=O->GetStringField(TEXT("id"));Cast.Name=Cast.Id;
        if(Conversations && Conversations->GetObjectField(TEXT("people"))->HasField(Cast.Id))
            Cast.Name=Conversations->GetObjectField(TEXT("people"))->GetObjectField(Cast.Id)->GetStringField(TEXT("name"));
        Cast.Body=TEXT("quinn");Cast.Height=Height;Person->Setup(Cast,nullptr);
        Person->Appearance=O->GetStringField(TEXT("appearance"));Person->Stops=Stops;
        Person->Cloth=Color(O->GetArrayField(TEXT("cloth")));Person->Trim=Color(O->GetArrayField(TEXT("trim")));
        Person->WalkSpeed=O->GetNumberField(TEXT("speed"));Person->PauseSeconds=O->GetNumberField(TEXT("pause"));
        Person->FinishSpawning(At);People.Add(Person);Named.Add(Cast.Id,Person);
    }
    for(const auto& Row:Config->GetArrayField(TEXT("people")))
    {
        const auto O=Row->AsObject();FString Friend;
        if(O->TryGetStringField(TEXT("companion"),Friend))
            if(auto* P=Named.FindRef(O->GetStringField(TEXT("id"))))P->SetCompanion(Named.FindRef(Friend));
    }
    for(const auto& Row:Config->GetArrayField(TEXT("animals")))
    {
        const auto O=Row->AsObject();TArray<FVector> Stops;
        for(const auto& P:O->GetArrayField(TEXT("route"))){FVector G;if(Ground(GetWorld(),Point(P->AsArray()),G))Stops.Add(G);}
        if(Stops.IsEmpty())continue;
        const FTransform At(FRotator(0,O->GetNumberField(TEXT("yaw")),0),Stops[0]+FVector(0,0,1));
        auto* Animal=GetWorld()->SpawnActorDeferred<ALaginaGoat>(ALaginaGoat::StaticClass(),At,this,nullptr,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
        Animal->Stops=Stops;Animal->Coat=Color(O->GetArrayField(TEXT("coat")));Animal->Phase=O->GetNumberField(TEXT("phase"));Animal->Size=O->GetNumberField(TEXT("size"));
        Animal->FinishSpawning(At);Animals.Add(Animal);
    }
    auto* Pot=LoadObject<UStaticMesh>(nullptr,TEXT("/Game/Lagina/Population/Props/SM_Amphora.SM_Amphora"));
    auto* Clay=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Lagina/Materials/M_LaginaClay.M_LaginaClay"));
    for(const auto& Row:Config->GetArrayField(TEXT("amphorae")))
    {
        const auto O=Row->AsObject();FVector G;if(!Ground(GetWorld(),Point(O->GetArrayField(TEXT("position"))),G))continue;
        auto* A=GetWorld()->SpawnActor<AStaticMeshActor>(G,FRotator::ZeroRotator);A->SetOwner(this);
        auto* M=A->GetStaticMeshComponent();M->SetMobility(EComponentMobility::Movable);M->SetStaticMesh(Pot);
        M->SetCollisionEnabled(ECollisionEnabled::NoCollision);M->SetCanEverAffectNavigation(false);
        if(Clay){auto* Mat=UMaterialInstanceDynamic::Create(Clay,A);Mat->SetVectorParameterValue(TEXT("Color"),Color(O->GetArrayField(TEXT("color"))));M->SetMaterial(0,Mat);}
        A->SetActorScale3D(FVector(O->GetNumberField(TEXT("size"))));Props.Add(A);
    }
    // Sparse, dry understory around the browsing animals; no grass on the sacred paving.
    auto* Grass=NewObject<UProceduralMeshComponent>(this);AddInstanceComponent(Grass);
    Grass->SetupAttachment(RootComponent);Grass->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Grass->SetCanEverAffectNavigation(false);Grass->RegisterComponent();
    TArray<FVector> V,N;TArray<int32> Tri;TArray<FVector2D> UV;
    FRandomStream Plants(271027);
    for(int32 Clump=0;Clump<160;++Clump)
    {
        const FVector Base(Plants.FRandRange(6670,7880),Plants.FRandRange(6100,6950),1);
        for(int32 Blade=0;Blade<9;++Blade)
        {
            const float A=Plants.FRandRange(0,2*PI),H=Plants.FRandRange(12,32),W=Plants.FRandRange(.6,1.2);
            const FVector Side(FMath::Cos(A),FMath::Sin(A),0),Bend(-Side.Y,Side.X,0);
            const FVector Start=Base+FVector(Plants.FRandRange(-10,10),Plants.FRandRange(-10,10),0);
            const int32 First=V.Num();
            for(int32 Level=0;Level<4;++Level)
            {
                const float T=Level/3.f;const FVector C=Start+FVector(0,0,H*T)+Bend*(H*.38f*T*T);
                for(int32 Edge=0;Edge<2;++Edge){V.Add(C+Side*((Edge?1:-1)*W*(1-T*.98f)));N.Add(Bend);UV.Add(FVector2D(Edge,T));}
                if(Level>0){const int32 B=First+(Level-1)*2;Tri.Append({B,B+1,B+2,B+1,B+3,B+2,B+2,B+1,B,B+2,B+3,B+1});}
            }
        }
    }
    Grass->CreateMeshSection_LinearColor(0,V,Tri,N,UV,TArray<FLinearColor>(),TArray<FProcMeshTangent>(),false);
    if(auto* Stone=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Lagina/Materials/M_LaginaStone.M_LaginaStone")))
    {
        auto* Straw=UMaterialInstanceDynamic::Create(Stone,this);Straw->SetVectorParameterValue(TEXT("Color"),FLinearColor(.22,.23,.095));
        Straw->SetScalarParameterValue(TEXT("Roughness"),.96f);Grass->SetMaterial(0,Straw);
    }
    UE_LOG(LogTemp,Log,TEXT("Lagina population ready: %d people, %d goats, %d amphorae"),People.Num(),Animals.Num(),Props.Num());
}
void ALaginaPopulation::EndPlay(const EEndPlayReason::Type Reason)
{
    for(auto P:People)if(IsValid(P))P->Destroy();
    for(auto A:Animals)if(IsValid(A))A->Destroy();
    for(auto P:Props)if(IsValid(P))P->Destroy();
    Super::EndPlay(Reason);
}
