// SPDX-License-Identifier: BSD-2-Clause
#include "LaginaTour.h"
#include "LaginaCeremony.h"
#include "LaginaEncounters.h"
#include "LaginaSanctuary.h"
#include "LaginaCommands.h"
#include "RoomCharacter.h"
#include "LaginaGuideCharacter.h"
#include "PipecatVoiceComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "NavigationSystem.h"
#include "NavigationPath.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "Dom/JsonObject.h"

DEFINE_LOG_CATEGORY_STATIC(LogLaginaTour,Log,All);

ULaginaTour::ULaginaTour() { PrimaryComponentTick.bCanEverTick=true; }

void ULaginaTour::Initialize(ALaginaSanctuary* InWorld, UPipecatVoiceComponent* InVoice)
{
    Sanctuary=InWorld;Voice=InVoice;
    FString Text;TSharedPtr<FJsonObject> Data;
    if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectConfigDir()/TEXT("LaginaTour.json"))) &&
       FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Data) && Data.IsValid())
    {
        for(const auto& Stop:Data->GetArrayField(TEXT("stops"))) Stops.Add(Stop->AsObject()->GetStringField(TEXT("id")));
        for(const auto& Pair:Data->GetObjectField(TEXT("commands"))->Values)
            for(const auto& Phrase:Pair.Value->AsArray()) Commands.Add(Phrase->AsString(),FString(Pair.Key));
    }
    if(Voice)
    {
        Voice->OnServerMessage.AddDynamic(this,&ULaginaTour::ServerMessage);
        Voice->OnBotStartedSpeaking.AddDynamic(this,&ULaginaTour::Speaking);
        Voice->OnBotStoppedSpeaking.AddDynamic(this,&ULaginaTour::Silent);
        Voice->OnBotInterrupted.AddDynamic(this,&ULaginaTour::Interrupted);
        Voice->OnUserStartedSpeaking.AddDynamic(this,&ULaginaTour::UserSpeaking);
        Voice->OnUserStoppedSpeaking.AddDynamic(this,&ULaginaTour::UserStoppedSpeaking);
        Voice->OnDisconnected.AddDynamic(this,&ULaginaTour::Disconnected);
    }
}

bool ULaginaTour::PathTo(const FVector& From,const FVector& To,TArray<FVector>& Out) const
{
    auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());FNavLocation Goal;
    if(!Nav || !Nav->ProjectPointToNavigation(To,Goal,FVector(150,150,300))) return false;
    auto* Path=UNavigationSystemV1::FindPathToLocationSynchronously(GetOwner(),From,Goal.Location);
    if(!Path || !Path->IsValid() || Path->IsPartial() || Path->PathPoints.Num()<2) return false;
    Out=Path->PathPoints;return true;
}

bool ULaginaTour::SpawnGuide()
{
    if(Guide) return true;
    auto* Player=UGameplayStatics::GetPlayerCharacter(this,0);
    auto* PC=UGameplayStatics::GetPlayerController(this,0);
    auto* Nav=FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
    if(!Player || !PC || !Nav) return false;
    FNavLocation Spot;bool bFound=false;
    for(float Angle:{0.f,45.f,-45.f,90.f,-90.f,180.f})
    {
        const FVector Candidate=Player->GetActorLocation()+FRotator(0,PC->GetControlRotation().Yaw+Angle,0).Vector()*230;
        TArray<FVector> Path;
        if(Nav->ProjectPointToNavigation(Candidate,Spot,FVector(100,100,300)) && PathTo(Player->GetActorLocation(),Spot.Location,Path))
        {bFound=true;break;}
    }
    if(!bFound) return false;
    FTransform Transform(FRotator(0,PC->GetControlRotation().Yaw+180,0),Spot.Location+FVector(0,0,100));
    Guide=GetWorld()->SpawnActorDeferred<ARoomCharacter>(ALaginaGuideCharacter::StaticClass(),Transform,nullptr,nullptr,ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
    if(!Guide) return false;
    FRoomCast Person;Person.Id=TEXT("thaleia");Person.Name=TEXT("Thaleia");Person.Body=TEXT("quinn");Person.Color=FLinearColor(.15,.40,.43);Person.Height=1;
    Guide->Setup(Person,nullptr);Guide->FinishSpawning(Transform);Guide->SetIntent(ERoomIntent::Wait);
    Guide->GetCapsuleComponent()->SetCanEverAffectNavigation(false);
    Guide->GetCharacterMovement()->MaxWalkSpeed=165;
    Guide->GetCharacterMovement()->bUseRVOAvoidance=false;
    Guide->Gesture(ERoomGesture::Wave);
    if(Voice) Voice->AttachVoiceTo(Guide->GetVoiceParent(),Guide->GetVoiceSocket());
    return true;
}

void ULaginaTour::Start()
{
    if(bActive) {Resume();return;}
    if(Sanctuary->GetEncounters())Sanctuary->GetEncounters()->End();
    if(Stops.IsEmpty() || !SpawnGuide())
    {Sanctuary->Status=TEXT("Tour navigation is preparing. Try T again in a moment.");return;}
    ++Session;Leg=0;bActive=true;bPaused=false;bArrived=false;StopId.Empty();
    Sanctuary->StopWalking();Sanctuary->SetFirstPerson(Sanctuary->IsFirstPerson());
    Follow(true);Sync(TEXT("started"));Visit(Stops[0]);
}

void ULaginaTour::Visit(const FString& Id)
{
    if(!bActive || !Guide || !Stops.Contains(Id)) return;
    const auto* Stop=Sanctuary->Landmarks.FindByPredicate([&](const FLaginaLandmark& L){return L.Id==Id;});
    TArray<FVector> Path;
    FVector From=Guide->GetActorLocation();
    // Keep the ceremonial leg on its paved approach instead of cutting diagonally
    // across the broad gateway stair and bare court. Other destinations remain
    // ordinary navmesh routes. Questions retain this already-built pending leg.
    const bool bProcession=bArrived && ((StopId==TEXT("entrance") && Id==TEXT("altar")) ||
        (StopId==TEXT("altar") && Id==TEXT("entrance")));
    if(bProcession && Sanctuary->ProcessionalWay.Num()>1)
    {
        const bool bOutward=Id==TEXT("altar");
        TArray<FVector> Way;
        // A long unconstrained nav query can choose another polygon corridor
        // beside the paving. Short centre-line legs preserve the ceremonial
        // route while still asking the navmesh for a complete, walkable path.
        for(int I=0;I<Sanctuary->ProcessionalWay.Num()-1;++I)
        {
            const FVector A=Sanctuary->ProcessionalWay[I],B=Sanctuary->ProcessionalWay[I+1];
            const int Parts=FMath::Max(1,FMath::CeilToInt(FVector::Dist2D(A,B)/400));
            for(int J=0;J<Parts;++J) Way.Add(FMath::Lerp(A,B,static_cast<float>(J)/Parts));
        }
        Way.Add(Sanctuary->ProcessionalWay.Last());
        for(int I=0;I<Way.Num();++I)
        {
            const FVector Via=Way[bOutward?I:Way.Num()-1-I];
            if(FVector::Dist2D(From,Via)<80) continue;
            TArray<FVector> Part;
            if(!PathTo(From,Via,Part)) {Pause();Sync(TEXT("blocked"));return;}
            Path.Append(Part);From=Part.Last();
        }
    }
    TArray<FVector> LastPart;
    if(!Stop || (FVector::Dist2D(From,Stop->Location)>80 && !PathTo(From,Stop->Location,LastPart)))
    {Pause();Sync(TEXT("blocked"));return;}
    Path.Append(LastPart);
    // Visiting the current location still needs the ordinary arrival machinery.
    if(Path.Num()<2 && !PathTo(Guide->GetActorLocation(),Stop->Location,Path))
    {Pause();Sync(TEXT("blocked"));return;}
    ++Leg;StopId=Id;GuidePath=MoveTemp(Path);GuidePoint=1;bArrived=false;bPaused=false;bWaiting=false;
    bStopExplained=false;bNarrationPending=false;bNarrationPlaying=false;
    bListening=false;Guide->SetThinking(false);Guide->SetListening(nullptr);Guide->SetHearsPlayer(false);
    GuideProgress=Guide->GetActorLocation();LastGuideProgress=GetWorld()->GetTimeSeconds();
    Guide->TalkTo(nullptr);Guide->Gesture(ERoomGesture::Beckon);
    Sanctuary->Status=TEXT("Following Thaleia to ")+Stop->Name;
    Sync(TEXT("departed"));
}

void ULaginaTour::Next()
{
    if(!bActive) {Start();return;}
    // A destination is not a completed stop. Questions and "next" must not
    // discard the journey (or an introduction interrupted at its threshold).
    if(!bArrived || !bStopExplained) {Resume();return;}
    Skip();
}
void ULaginaTour::Skip()
{
    if(!bActive) {Start();return;}
    const int32 Index=Stops.Find(StopId);
    if(Index+1>=Stops.Num()) {Pause();Sync(TEXT("complete"));return;}
    Visit(Stops[Index+1]);
}
void ULaginaTour::Pause()
{
    if(!bActive) return;
    bPaused=true;
    bNarrationPending=false;bNarrationPlaying=false;
    if(Guide) Guide->GetCharacterMovement()->StopMovementImmediately();
    if(bFollow) if(auto* P=UGameplayStatics::GetPlayerCharacter(this,0)) P->GetCharacterMovement()->StopMovementImmediately();
    Sync(TEXT("paused"));
}
void ULaginaTour::Resume()
{
    if(!bActive) {Start();return;}
    bListening=false;
    if(Guide) {Guide->SetThinking(false);Guide->SetListening(nullptr);Guide->SetHearsPlayer(false);}
    if(bArrived)
    {
        if(bStopExplained) {Skip();return;}
        bPaused=false;Sync(TEXT("replay"));return;
    }
    bPaused=false;LastGuideProgress=GetWorld()->GetTimeSeconds();Sync(TEXT("resumed"));
}
void ULaginaTour::End()
{
    if(!bActive) return;
    Pause();Follow(false);bActive=false;bArrived=false;GuidePath.Reset();Sync(TEXT("ended"));
    if(Guide)
    {
        if(Voice) Voice->AttachVoiceTo(Sanctuary->GetRootComponent());
        Guide->Destroy();Guide=nullptr;
    }
}
void ULaginaTour::Follow(bool bEnabled)
{
    const bool bEnable=bActive && bEnabled;
    if(auto* P=UGameplayStatics::GetPlayerCharacter(this,0))
    {
        if(bEnable && !bFollow) {ManualWalkSpeed=P->GetCharacterMovement()->MaxWalkSpeed;FollowSpeed=0;}
        else if(!bEnable && bFollow) {P->GetCharacterMovement()->MaxWalkSpeed=ManualWalkSpeed;FollowSpeed=0;}
    }
    bFollow=bEnable;FollowPath.Reset();NextFollowPlan=0;
    if(bFollow) Sanctuary->StopWalking();
    LastFollowProgress=GetWorld()->GetTimeSeconds();
    if(auto* P=UGameplayStatics::GetPlayerCharacter(this,0)) FollowProgress=P->GetActorLocation();
    Sync();
}
bool ULaginaTour::Handle(const FString& Text)
{
    const FString Words=LaginaCommands::Normalize(Text);
    const FString* Action=Commands.Find(Words);
    if(!Action) return false;
    if(*Action==TEXT("start")) Start();
    else if(!bActive) return false;
    else if(*Action==TEXT("pause")) Pause();
    else if(*Action==TEXT("resume")) Resume();
    else if(*Action==TEXT("next")) Next();
    else if(*Action==TEXT("skip")) Skip();
    else if(*Action==TEXT("end")) End();
    else if(*Action==TEXT("follow")) {Follow(true);bPaused=false;}
    else if(*Action==TEXT("manual")) Follow(false);
    return true;
}

void ULaginaTour::Sync(const FString& Event)
{
    auto Data=MakeShared<FJsonObject>();
    Data->SetNumberField(TEXT("session"),Session);Data->SetNumberField(TEXT("leg"),Leg);Data->SetNumberField(TEXT("seq"),++EventSequence);
    Data->SetBoolField(TEXT("active"),bActive);Data->SetBoolField(TEXT("paused"),bPaused);Data->SetBoolField(TEXT("following"),bFollow);
    Data->SetBoolField(TEXT("explained"),bStopExplained);
    Data->SetStringField(TEXT("lighting"),Sanctuary->IsNightMode()?TEXT("night"):TEXT("day"));
    if(Sanctuary->GetCeremony())Data->SetObjectField(TEXT("ceremony"),Sanctuary->GetCeremony()->State());
    Data->SetStringField(TEXT("stop"),StopId);Data->SetStringField(TEXT("phase"),bArrived?TEXT("arrived"):TEXT("walking"));Data->SetStringField(TEXT("event"),Event);
    if(auto* P=UGameplayStatics::GetPlayerCharacter(this,0))
    {
        float Best=MAX_flt;FString Nearest;
        for(const auto& L:Sanctuary->Landmarks) {const float D=FVector::Dist(P->GetActorLocation(),L.Location);if(D<Best){Best=D;Nearest=L.Id;}}
        Data->SetStringField(TEXT("near"),Nearest);Data->SetNumberField(TEXT("near_distance_m"),Best/100);
    }
    FString Json;FJsonSerializer::Serialize(Data,TJsonWriterFactory<>::Create(&Json));
    if(Voice && Voice->IsReady()) Voice->SendClientMessage(TEXT("tour-state"),Json);
    if(Event!=TEXT("sync")) UE_LOG(LogLaginaTour,Log,TEXT("Tour %s: session %d leg %d stop %s"),*Event,Session,Leg,*StopId);
}
void ULaginaTour::ServerMessage(const FString& Json)
{
    TSharedPtr<FJsonObject> Data;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),Data) || !Data) return;
    FString Type;Data->TryGetStringField(TEXT("type"),Type);
    if(Type==TEXT("tour-service")) {bVoiceRouter=true;Sync();}
    else if(Type==TEXT("avatar-command")) Sanctuary->ApplyAvatarCommand(Data);
    else if(Type==TEXT("avatar-plan")) Sanctuary->ApplyAvatarPlan(Data);
    else if(Type==TEXT("tour-command"))
    {FString Text;if(Data->TryGetStringField(TEXT("text"),Text) && Text.Len()<300) Sanctuary->Command(Text);}
    else if(Type==TEXT("tour-narration") && bActive && bArrived && !bPaused)
    {
        // Only speech belonging to this exact visit can complete its introduction.
        double SpeechSession=0,SpeechLeg=0;
        if(Data->TryGetNumberField(TEXT("session"),SpeechSession) && Data->TryGetNumberField(TEXT("leg"),SpeechLeg)
           && SpeechSession==Session && SpeechLeg==Leg)
        {bNarrationPending=true;bNarrationPlaying=false;}
    }
    else if(Type==TEXT("tour-question") && bActive) {UserSpeaking();UserStoppedSpeaking();}
    else if(Type==TEXT("tour-error")) {Pause();Sanctuary->VoiceStatus=TEXT("Guide voice unavailable. Movement controls still work.");}
}
void ULaginaTour::Speaking()
{
    bSpeaking=true;bListening=false;
    if(bNarrationPending) bNarrationPlaying=true;
    if(Guide)
    {
        Guide->SetThinking(false);Guide->SetHearsPlayer(false);Guide->SetListening(nullptr);
        Guide->TalkTo(UGameplayStatics::GetPlayerPawn(this,0));
    }
}
void ULaginaTour::Silent()
{
    bSpeaking=false;
    if(bNarrationPending && bNarrationPlaying && bArrived && !bPaused)
    {bStopExplained=true;Sync(TEXT("narrated"));}
    bNarrationPending=false;bNarrationPlaying=false;
    if(Guide) {Guide->SetThinking(false);Guide->TalkTo(nullptr);}
}
void ULaginaTour::Interrupted()
{
    bNarrationPending=false;bNarrationPlaying=false;Silent();
}
void ULaginaTour::UserSpeaking()
{
    if(!bActive || !Guide) return;
    // Freeze at turn START, before recognition/LLM latency can carry us past
    // the destination. Do not send a second Pipecat interruption after an answer.
    bPaused=true;bNarrationPending=false;bNarrationPlaying=false;
    Guide->GetCharacterMovement()->StopMovementImmediately();
    if(bFollow) if(auto* P=UGameplayStatics::GetPlayerCharacter(this,0)) P->GetCharacterMovement()->StopMovementImmediately();
    auto* Visitor=UGameplayStatics::GetPlayerPawn(this,0);
    if(!bListening) Guide->Gesture(ERoomGesture::Nod,.25f);
    bListening=true;
    Guide->SetThinking(false);Guide->SetHearsPlayer(true);Guide->SetListening(Visitor);Guide->TalkTo(nullptr);
    Sync(TEXT("question"));
}
void ULaginaTour::UserStoppedSpeaking()
{
    if(!bActive || !Guide) return;
    bListening=false;Guide->SetHearsPlayer(false);Guide->SetThinking(true);
}
void ULaginaTour::Disconnected() {bVoiceRouter=false;Interrupted();Pause();Sanctuary->OnVoiceError(TEXT("Tour voice disconnected"));}

void ULaginaTour::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Fn)
{
    Super::TickComponent(Delta,Type,Fn);
    if(!bActive || !Guide) return;
    auto* P=UGameplayStatics::GetPlayerCharacter(this,0);auto* PC=UGameplayStatics::GetPlayerController(this,0);
    if(!P || !PC) return;
    const double Now=GetWorld()->GetTimeSeconds();
    if(Now>=NextSync) {NextSync=Now+2;Sync();}
    Guide->SetVoiceLevel(Voice?Voice->GetBotVoiceLevel():0);
    if(auto* Human=Cast<ALaginaGuideCharacter>(Guide))
        Human->SetPerformance(Voice?Voice->GetBotVoiceLevel():0,bSpeaking,bListening);
    // Manual takeover must restore the walking limit even during an answer or
    // pause. Polling only WASD missed the pawn's arrow-key movement mappings.
    if(bFollow && Sanctuary->HasManualMovementInput()) Follow(false);
    if(PC->WasInputKeyJustPressed(EKeys::SpaceBar)) {Pause();Follow(false);}
    const float Separation=FVector::Dist2D(P->GetActorLocation(),Guide->GetActorLocation());
    if(bPaused || bSpeaking)
    {FollowSpeed=0;LastGuideProgress=Now;LastFollowProgress=Now;return;}
    // A little hysteresis avoids a stop/start shuffle when the visitor reaches the waiting distance.
    bWaiting=Separation>(bWaiting?450:700);
    if(bWaiting) LastGuideProgress=Now;
    if(!bWaiting && !bArrived && GuidePath.IsValidIndex(GuidePoint))
    {
        FVector To=GuidePath[GuidePoint]-Guide->GetActorLocation();To.Z=0;
        if(To.Size()<55)
        {
            if(GuidePoint+1<GuidePath.Num()) ++GuidePoint;
            else if(Separation<430 && FMath::Abs(P->GetActorLocation().Z-Guide->GetActorLocation().Z)<180)
            {
                bArrived=true;bStopExplained=!bVoiceRouter;Guide->GetCharacterMovement()->StopMovementImmediately();
                Guide->TalkTo(P);Sanctuary->Status=TEXT("Ask Thaleia a question, or say next stop.");Sync(TEXT("arrived"));
            }
            To=GuidePath[GuidePoint]-Guide->GetActorLocation();To.Z=0;
        }
        if(!bArrived && To.Size()>=55) Guide->AddMovementInput(To.GetSafeNormal());
        if(FVector::Dist2D(GuideProgress,Guide->GetActorLocation())>35)
        {GuideProgress=Guide->GetActorLocation();LastGuideProgress=Now;}
        if(!bArrived && To.Size()>=55 && Now-LastGuideProgress>5)
        {
            FHitResult Hit;
            FCollisionQueryParams Query(SCENE_QUERY_STAT(LaginaTourObstruction),false,Guide);
            const auto* Capsule=Guide->GetCapsuleComponent();
            GetWorld()->SweepSingleByChannel(Hit,Guide->GetActorLocation(),Guide->GetActorLocation()+To.GetSafeNormal()*100,
                FQuat::Identity,ECC_Pawn,FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(),Capsule->GetScaledCapsuleHalfHeight()),Query);
            UE_LOG(LogLaginaTour,Warning,TEXT("Guide blocked toward %s at path point %d/%d: %s.%s, normal %s"),
                *GuidePath[GuidePoint].ToString(),GuidePoint,GuidePath.Num(),*GetNameSafe(Hit.GetActor()),*GetNameSafe(Hit.GetComponent()),*Hit.ImpactNormal.ToString());
            Pause();Sync(TEXT("blocked"));
        }
    }
    if(bFollow && !bPaused)
    {
        // Match the guide's pace, correcting the following distance gently.
        // Full-speed input above 210 cm and braking below it produced repeated
        // camera surges even when the guide herself walked at a constant speed.
        const float GuideSpeed=(bArrived || bWaiting)?0.f:Guide->GetVelocity().Size2D();
        const float DesiredGap=bArrived?210.f:240.f;
        const float TargetSpeed=Separation<100?0.f:FMath::Clamp(GuideSpeed+.8f*(Separation-DesiredGap),0.f,ManualWalkSpeed);
        FollowSpeed=FMath::FInterpTo(FollowSpeed,TargetSpeed,Delta,4.f);
        P->GetCharacterMovement()->MaxWalkSpeed=FollowSpeed;
        if(FollowSpeed<2)
        {LastFollowProgress=Now;return;}
        if(Now>=NextFollowPlan)
        {
            NextFollowPlan=Now+.2;FollowPoint=1;
            if(!PathTo(P->GetActorLocation(),Guide->GetActorLocation(),FollowPath))
            {Follow(false);Pause();Sync(TEXT("blocked"));return;}
        }
        if(FollowPath.IsValidIndex(FollowPoint))
        {
            FVector To=FollowPath[FollowPoint]-P->GetActorLocation();To.Z=0;
            if(To.Size()<60 && FollowPoint+1<FollowPath.Num()) To=FollowPath[++FollowPoint]-P->GetActorLocation();
            To.Z=0;P->AddMovementInput(To.GetSafeNormal());
            float MX=0,MY=0;PC->GetInputMouseDelta(MX,MY);
            if(FMath::Abs(MX)+FMath::Abs(MY)<.1f)
            {FRotator Aim=To.Rotation();Aim.Pitch=0;PC->SetControlRotation(FMath::RInterpTo(PC->GetControlRotation(),Aim,Delta,2));}
        }
        if(FVector::Dist2D(FollowProgress,P->GetActorLocation())>35)
        {FollowProgress=P->GetActorLocation();LastFollowProgress=Now;}
        if(Now-LastFollowProgress>5) {Follow(false);Pause();Sync(TEXT("blocked"));}
    }
    else LastFollowProgress=Now;
}
