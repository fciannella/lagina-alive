// SPDX-License-Identifier: BSD-2-Clause
#include "LaginaGuideCharacter.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Animation/BlendSpace.h"
#include "RoomCharacterAnim.h"
#include "LaginaMetaHumanFaceAnim.h"
#include "Components/ChildActorComponent.h"
#include "Components/LODSyncComponent.h"
#include "GroomComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

ALaginaGuideCharacter::ALaginaGuideCharacter()
{
    MetaHuman=CreateDefaultSubobject<UChildActorComponent>(TEXT("MetaHumanAppearance"));
    MetaHuman->SetupAttachment(GetMesh());
    Costume=CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("AncientClothing"));
    Costume->SetupAttachment(GetMesh());
    Costume->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

bool ALaginaGuideCharacter::SetupMetaHuman()
{
    if(FParse::Param(FCommandLine::Get(),TEXT("LaginaLegacyGuide"))) return false;
    auto* Clothes=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Lagina/Characters/ThaleiaMetaHuman/Wardrobe/SK_ThaleiaCostume.SK_ThaleiaCostume"));
    auto* Walk=LoadObject<UBlendSpace>(nullptr,TEXT("/Game/Lagina/Characters/ThaleiaMetaHuman/Animation/Thaleia_BS_Idle_Walk_Run.Thaleia_BS_Idle_Walk_Run"));
    auto* AppearanceClass=LoadClass<AActor>(nullptr,TEXT("/Game/MetaHumans/Thaleia/BP_Thaleia.BP_Thaleia_C"));
    if(!Clothes || !Walk || !AppearanceClass) return false;
    MetaHuman->SetChildActorClass(AppearanceClass);
    AActor* Appearance=MetaHuman->GetChildActor();
    if(!Appearance) return false;
    // This actor supplies appearance only. The guide's capsule owns collision
    // and must not be obstructed by modular clothing, hair or their nav geometry.
    Appearance->SetActorEnableCollision(false);
    TArray<UPrimitiveComponent*> Visuals;
    Appearance->GetComponents(Visuals);
    for(auto* Visual:Visuals) Visual->SetCanEverAffectNavigation(false);
    TArray<USkeletalMeshComponent*> Parts;
    Appearance->GetComponents(Parts);
    USkeletalMesh* Body=nullptr;
    for(auto* Part:Parts)
    {
        if(Part->GetFName()==TEXT("Face")) Face=Part;
        if(Part->GetFName()==TEXT("Body")) Body=Part->GetSkeletalMeshAsset();
    }
    if(!Face || !Body)
    {
        MetaHuman->DestroyChildActor();
        return false;
    }
    // Omit skin that is always concealed by the chiton. Skinned skirts do not
    // have live cloth collision and must not reveal the legs on a long stride.
    auto* ClothedBody=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Lagina/Characters/ThaleiaMetaHuman/Wardrobe/SK_ThaleiaClothedBody.SK_ThaleiaClothedBody"));
    // Keep the complete MetaHuman as the animation driver, including its
    // corrective rig. The trimmed skin is a render-only follower.
    GetMesh()->SetSkeletalMeshAsset(Body);
    GetMesh()->SetHiddenInGame(ClothedBody!=nullptr,false);
    GetMesh()->SetCastShadow(ClothedBody==nullptr);
    GetMesh()->SetForcedLOD(1); // LOD 0: retain the bones needed by the costume.
    GetMesh()->bEnableUpdateRateOptimizations=false;
    GetMesh()->EmptyOverrideMaterials();
    GetMesh()->SetAnimInstanceClass(URoomCharacterAnim::StaticClass());
    if(auto* Anim=Cast<URoomCharacterAnim>(GetMesh()->GetAnimInstance()))
    {
        Anim->SetAnimationAsset(Walk,true,1.f);
        Anim->SetPlaying(true);
    }
    for(auto* Part:Parts)
    {
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        Part->bEnableUpdateRateOptimizations=false;
        if(Part->GetFName()==TEXT("Body"))
        {
            if(ClothedBody) Part->SetSkeletalMeshAsset(ClothedBody);
            Part->SetLeaderPoseComponent(GetMesh());
            Part->SetHiddenInGame(ClothedBody==nullptr,false);
            Part->SetCastShadow(ClothedBody!=nullptr);
            Part->AddTickPrerequisiteComponent(GetMesh());
        }
        else if(Part!=Face)
        {
            // The assembly's contemporary outfit is replaced by our costume.
            Part->SetHiddenInGame(true,true);
            Part->SetCastShadow(false);
        }
    }
    Face->SetAnimInstanceClass(ULaginaMetaHumanFaceAnim::StaticClass());
    Face->AddTickPrerequisiteComponent(GetMesh());
    if(auto* Anim=Cast<ULaginaMetaHumanFaceAnim>(Face->GetAnimInstance())) Anim->BodySource=GetMesh();
    Costume->SetSkeletalMeshAsset(Clothes);
    if(bCeremonialAppearance)
    {
        // Separate materials leave Thaleia's own costume unchanged.
        for(int32 I=0;I<Costume->GetNumMaterials();++I)
        {
            auto* Existing=Costume->GetMaterial(I);if(!Existing)continue;
            const TCHAR* Name=Existing->GetName().Contains(TEXT("Ivory"))?TEXT("M_ProcessionIvory"):
                Existing->GetName().Contains(TEXT("teal"))?TEXT("M_ProcessionPurple"):nullptr;
            if(Name)if(auto* M=LoadObject<UMaterialInterface>(nullptr,*FString::Printf(TEXT("/Game/Lagina/Ceremony/%s.%s"),Name,Name)))Costume->SetMaterial(I,M);
        }
    }
    Costume->SetLeaderPoseComponent(GetMesh());
    Costume->AddTickPrerequisiteComponent(GetMesh());
    Costume->bEnableUpdateRateOptimizations=false;
    Costume->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    TArray<UGroomComponent*> Grooms;
    Appearance->GetComponents(Grooms);
    for(auto* Groom:Grooms)
    {
        Groom->SetUseCards(true);
        Groom->SimulationSettings.bOverrideSettings=true;
        Groom->SetEnableSimulation(false);
    }
    if(auto* LOD=Appearance->FindComponentByClass<ULODSyncComponent>()) LOD->ForcedLOD=1;
    bMetaHumanAppearance=true;
    UE_LOG(LogTemp,Display,TEXT("Thaleia MetaHuman ready: fitted costume, retargeted locomotion, RigLogic face, hair cards"));
    return true;
}

void ALaginaGuideCharacter::BeginPlay()
{
    Super::BeginPlay();
    if(SetupMetaHuman())
    {
        bHumanAppearance=true;
        if(auto* Light=FindComponentByClass<UPointLightComponent>()) Light->SetVisibility(false);
        return;
    }
    if(auto* Human=LoadObject<USkeletalMesh>(nullptr,TEXT("/Game/Lagina/Characters/Thaleia/SK_Thaleia.SK_Thaleia")))
    {
        GetMesh()->SetSkeletalMeshAsset(Human);
        GetMesh()->EmptyOverrideMaterials();
        GetMesh()->InitAnim(true);
        // Replacing the mesh recreates the anim instance. Restore its base
        // locomotion asset before RoomRig adds gaze and gestures on top.
        if(auto* Anim=Cast<URoomCharacterAnim>(GetMesh()->GetAnimInstance()))
        {
            if(auto* Walk=LoadObject<UBlendSpace>(nullptr,TEXT("/Game/Characters/Mannequins/Anims/Unarmed/BS_Idle_Walk_Run.BS_Idle_Walk_Run")))
            {
                Anim->SetAnimationAsset(Walk,true,1.f);
                Anim->SetPlaying(true);
            }
        }
        bHumanAppearance=true;
        // Skin is lit by the sanctuary, without the mannequin's coloured aura.
        if(auto* Light=FindComponentByClass<UPointLightComponent>()) Light->SetVisibility(false);
    }
    else UE_LOG(LogTemp,Display,TEXT("Using the Unreal template character for Thaleia"));
}

void ALaginaGuideCharacter::SetPerformance(float VoiceLevel,bool bSpeaking,bool bListening)
{
    SpeechLevel=FMath::Clamp(VoiceLevel,0.f,1.f);bTalking=bSpeaking;bAttentive=bListening;
}

void ALaginaGuideCharacter::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if(!bHumanAppearance) return;
    BlinkIn-=DeltaSeconds;
    if(BlinkIn<=0 && BlinkTime<0) {BlinkTime=0;BlinkIn=FMath::FRandRange(2.8f,6.2f);}
    float Blink=0;
    if(BlinkTime>=0)
    {
        BlinkTime+=DeltaSeconds;
        Blink=FMath::Sin(FMath::Clamp(BlinkTime/.16f,0.f,1.f)*PI);
        if(BlinkTime>=.16f) BlinkTime=-1;
    }
    // Audio amplitude provides a restrained first mouth pass, not phoneme visemes.
    Jaw=FMath::FInterpTo(Jaw,bTalking?FMath::Clamp(SpeechLevel*2.4f,0.f,.55f):0.f,DeltaSeconds,22.f);
    Smile=FMath::FInterpTo(Smile,bAttentive?.12f:.045f,DeltaSeconds,2.f);
    if(bMetaHumanAppearance && Face)
    {
        if(auto* Anim=Cast<ULaginaMetaHumanFaceAnim>(Face->GetAnimInstance()))
        {
            Anim->BodySource=GetMesh();
            Anim->Blink=Blink;Anim->Jaw=Jaw;Anim->Smile=Smile;
        }
        return;
    }
    GetMesh()->SetMorphTarget(TEXT("eyeBlinkLeft"),Blink);
    GetMesh()->SetMorphTarget(TEXT("eyeBlinkRight"),Blink);
    GetMesh()->SetMorphTarget(TEXT("jawOpen"),Jaw);
    GetMesh()->SetMorphTarget(TEXT("mouthSmileLeft"),Smile);
    GetMesh()->SetMorphTarget(TEXT("mouthSmileRight"),Smile);
}
