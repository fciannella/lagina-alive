// SPDX-License-Identifier: BSD-2-Clause
#include "LaginaSanctuary.h"
#include "LaginaCeremony.h"
#include "LaginaAvatarCommands.h"
#include "LaginaTour.h"
#include "PipecatVoiceComponent.h"
#include "Components/CapsuleComponent.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NavigationSystem.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogLaginaExploration,Log,All);
namespace
{
FVector ReadPoint(const TSharedPtr<FJsonObject>& D,const TCHAR* Name)
{
    const auto& A=D->GetArrayField(Name);return FVector(A[0]->AsNumber(),A[1]->AsNumber(),A[2]->AsNumber());
}
TArray<TSharedPtr<FJsonValue>> Point(FVector P)
{return {MakeShared<FJsonValueNumber>(P.X),MakeShared<FJsonValueNumber>(P.Y),MakeShared<FJsonValueNumber>(P.Z)};}
void Transmit(UPipecatVoiceComponent* Voice,const TCHAR* Type,const TSharedPtr<FJsonObject>& Data)
{
    if(!Voice || !Voice->IsReady())return;
    FString Json;FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<>::Create(&Json));
    Voice->SendClientMessage(Type,Json);
}
}

void ALaginaSanctuary::LoadExploration()
{
    FString Text;
    if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectConfigDir()/TEXT("LaginaExploration.json"))) ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Exploration))return;
    for(const auto& V:Exploration->GetArrayField(TEXT("targets")))
    {
        const auto D=V->AsObject();FLaginaLandmark L;
        L.Id=D->GetStringField(TEXT("id"));L.Name=D->GetStringField(TEXT("name"));
        L.Location=ReadPoint(D,TEXT("location"))*100;L.LookAt=ReadPoint(D,TEXT("look_at"))*100;
        ExplorationTargets.Add(L);
    }
}
const FLaginaLandmark* ALaginaSanctuary::FindAvatarTarget(const FString& Id) const
{
    auto Matches=[&](const FLaginaLandmark& L){return L.Id.Equals(Id,ESearchCase::IgnoreCase);};
    if(const auto* L=Landmarks.FindByPredicate(Matches))return L;
    return ExplorationTargets.FindByPredicate(Matches);
}
TSharedPtr<FJsonObject> ALaginaSanctuary::AvatarState() const
{
    auto D=MakeShared<FJsonObject>();
    D->SetNumberField(TEXT("seq"),AvatarStateSeq);D->SetNumberField(TEXT("epoch"),AvatarEpoch);
    D->SetStringField(TEXT("active_request"),AvatarRequest);
    D->SetBoolField(TEXT("tour_active"),Tour && Tour->IsActive());
    if(!Avatar)return D;
    const FVector Position=Avatar->GetActorLocation()/100;
    FVector Feet=Position;Feet.Z-=Avatar->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()/100;
    auto Area=MakeShared<FJsonObject>();Area->SetStringField(TEXT("id"),TEXT("court"));
    Area->SetStringField(TEXT("name"),TEXT("Open sanctuary grounds"));Area->SetBoolField(TEXT("enclosed"),false);
    Area->SetArrayField(TEXT("exits"),{});
    if(Exploration)for(const auto& V:Exploration->GetArrayField(TEXT("areas")))
    {
        const auto A=V->AsObject();const FVector Local=FRotator(0,A->GetNumberField(TEXT("yaw")),0).UnrotateVector(Feet-ReadPoint(A,TEXT("center")));
        const FBox Bounds(ReadPoint(A,TEXT("min")),ReadPoint(A,TEXT("max")));
        if(Bounds.IsInsideOrOn(Local))
        {
            for(const TCHAR* K:{TEXT("id"),TEXT("name")})Area->SetStringField(K,A->GetStringField(K));
            Area->SetBoolField(TEXT("enclosed"),A->GetBoolField(TEXT("enclosed")));
            Area->SetArrayField(TEXT("exits"),A->GetArrayField(TEXT("exits")));break;
        }
    }
    D->SetObjectField(TEXT("area"),Area);D->SetArrayField(TEXT("position_m"),Point(Feet));
    if(auto* PC=UGameplayStatics::GetPlayerController(this,0))
    {D->SetNumberField(TEXT("heading_degrees"),PC->GetControlRotation().Yaw);D->SetNumberField(TEXT("pitch_degrees"),FRotator::NormalizeAxis(PC->GetControlRotation().Pitch));}
    D->SetStringField(TEXT("view"),bOverview?TEXT("map"):DetailView>=0?TEXT("detail"):bFirstPerson?TEXT("first_person"):TEXT("third_person"));
    D->SetStringField(TEXT("lighting"),IsNightMode()?TEXT("night"):TEXT("day"));
    if(Ceremony)D->SetObjectField(TEXT("ceremony"),Ceremony->State());
    auto Motion=MakeShared<FJsonObject>();
    Motion->SetBoolField(TEXT("moving"),bWalking || IsVoiceWalking() || Avatar->GetVelocity().Size2D()>5);
    Motion->SetStringField(TEXT("kind"),bWalking?TEXT("navigation"):IsVoiceWalking()?TEXT("relative"):Avatar->GetVelocity().Size2D()>5?TEXT("manual"):TEXT("idle"));
    Motion->SetStringField(TEXT("destination"),bWalking?Destination:TEXT(""));
    Motion->SetStringField(TEXT("gait"),bVoiceSpeedOverride && VoiceTravelSpeed>VoiceSavedWalkSpeed*1.5?TEXT("run"):TEXT("walk"));
    Motion->SetNumberField(TEXT("speed_m_s"),Avatar->GetVelocity().Size2D()/100);
    Motion->SetNumberField(TEXT("distance_remaining_m"),VoiceDistanceRemaining<0?0:VoiceDistanceRemaining/100);
    D->SetObjectField(TEXT("motion"),Motion);
    TArray<TSharedPtr<FJsonValue>> Targets;
    auto AddTarget=[&](const FLaginaLandmark& L,const FString& Description)
    {
        auto T=MakeShared<FJsonObject>();T->SetStringField(TEXT("id"),L.Id);T->SetStringField(TEXT("name"),L.Name);
        T->SetStringField(TEXT("description"),Description);T->SetNumberField(TEXT("distance_m"),FVector::Dist2D(Avatar->GetActorLocation(),L.Location)/100);
        Targets.Add(MakeShared<FJsonValueObject>(T));
    };
    for(const auto& L:Landmarks)AddTarget(L,L.Name);
    if(Exploration)for(const auto& V:Exploration->GetArrayField(TEXT("targets")))
    {const auto T=V->AsObject();if(const auto* L=FindAvatarTarget(T->GetStringField(TEXT("id"))))AddTarget(*L,T->GetStringField(TEXT("description")));}
    D->SetArrayField(TEXT("targets"),Targets);
    D->SetBoolField(TEXT("navigation_ready"),!UNavigationSystemV1::IsNavigationBeingBuilt(GetWorld()));
    if(LastAvatarResult)D->SetObjectField(TEXT("last_result"),LastAvatarResult);
    return D;
}
void ALaginaSanctuary::SendAvatarState()
{
    ++AvatarStateSeq;Transmit(Voice,TEXT("avatar-state"),AvatarState());
    AvatarNextState=GetWorld()->GetTimeSeconds()+.5;
}
void ALaginaSanctuary::AvatarResult(const FString& State,const FString& Reason)
{
    auto D=MakeShared<FJsonObject>();D->SetStringField(TEXT("request_id"),AvatarRequest);
    D->SetStringField(TEXT("status"),State);D->SetStringField(TEXT("reason"),Reason);
    D->SetNumberField(TEXT("step"),AvatarStep);D->SetNumberField(TEXT("epoch"),AvatarEpoch);
    if(AvatarPlan.IsValidIndex(AvatarStep))D->SetObjectField(TEXT("action"),AvatarPlan[AvatarStep]);
    LastAvatarResult=D;Transmit(Voice,TEXT("avatar-result"),D);AvatarNextState=0;
    UE_LOG(LogLaginaExploration,Log,TEXT("Avatar plan %s step %d: %s %s"),*AvatarRequest,AvatarStep,*State,*Reason);
}
void ALaginaSanctuary::CancelAvatarPlan(const FString& Reason)
{
    if(bApplyingAvatarPlan)return;
    ++AvatarEpoch;
    if(!AvatarPlan.IsEmpty())AvatarResult(TEXT("cancelled"),Reason);
    AvatarPlan.Reset();AvatarRequest.Empty();AvatarWait.Empty();AvatarStep=-1;AvatarNextState=0;
}
bool ALaginaSanctuary::ApplyAvatarPlan(const TSharedPtr<FJsonObject>& D)
{
    if(!D)return false;
    FString Id;D->TryGetStringField(TEXT("request_id"),Id);
    if(Id.IsEmpty() || Id.Len()>64 || AvatarSeenRequests.Contains(Id))return false;
    auto Reject=[&](const TCHAR* Reason)
    {
        auto R=MakeShared<FJsonObject>();R->SetStringField(TEXT("request_id"),Id);R->SetStringField(TEXT("status"),TEXT("rejected"));
        R->SetStringField(TEXT("reason"),Reason);R->SetNumberField(TEXT("step"),-1);R->SetNumberField(TEXT("epoch"),AvatarEpoch);
        LastAvatarResult=R;Transmit(Voice,TEXT("avatar-result"),R);AvatarNextState=0;return false;
    };
    double Epoch=-1;const TArray<TSharedPtr<FJsonValue>>* Actions=nullptr;
    if(!D->HasTypedField<EJson::Number>(TEXT("epoch")) || !D->TryGetNumberField(TEXT("epoch"),Epoch) || Epoch!=AvatarEpoch ||
        (Tour && Tour->IsActive()))return Reject(TEXT("state_changed"));
    FString Type;
    if(!D->TryGetStringField(TEXT("type"),Type) || Type!=TEXT("avatar-plan") ||
        !D->TryGetArrayField(TEXT("actions"),Actions) || Actions->Num()<1 || Actions->Num()>4)return Reject(TEXT("invalid"));
    const TSet<FString> Fields={TEXT("type"),TEXT("request_id"),TEXT("epoch"),TEXT("actions")};
    for(const auto& P:D->Values)if(!Fields.Contains(FString(*P.Key)))return Reject(TEXT("invalid"));
    TArray<TSharedPtr<FJsonObject>> Validated;
    for(int32 I=0;I<Actions->Num();++I)
    {
        const auto& V=(*Actions)[I];FLaginaAvatarCommand C;
        if(!V || V->Type!=EJson::Object || !ParseLaginaAvatarCommand(*V->AsObject(),C))return Reject(TEXT("invalid"));
        if(!C.Destination.IsEmpty() && !FindAvatarTarget(C.Destination))return Reject(TEXT("invalid"));
        if(I+1<Actions->Num() && (C.Action==TEXT("continuous_turn") || (C.Action==TEXT("move") && C.DistanceM==0)))return Reject(TEXT("invalid"));
        Validated.Add(V->AsObject());
    }
    // A speed adjustment updates the current journey, including its remaining
    // steps and completion report. It must not discard the navigation owner.
    const TSet<FString> Scenery={TEXT("lighting"),TEXT("procession"),TEXT("place_pomegranate"),TEXT("undo_placement")};
    const bool bLightingOnly=Validated.Num()==1 && Scenery.Contains(Validated[0]->GetStringField(TEXT("action")));
    if(bLightingOnly || (Validated.Num()==1 && Validated[0]->GetStringField(TEXT("action"))==TEXT("pace") &&
        !AvatarPlan.IsEmpty() && (bWalking || IsVoiceWalking())))
    {
        bool Applied=false;{TGuardValue<bool> Applying(bApplyingAvatarPlan,true);Applied=ApplyAvatarCommand(Validated[0]);}
        if(!Applied)
        {
            const FString Action=Validated[0]->GetStringField(TEXT("action"));
            return Reject(Action==TEXT("place_pomegranate")?TEXT("placement_unavailable"):Action==TEXT("undo_placement")?TEXT("nothing_to_undo"):Action==TEXT("procession")?TEXT("procession_unavailable"):TEXT("blocked"));
        }
        ++AvatarEpoch;if(AvatarSeenRequests.Num()>=128)AvatarSeenRequests.Reset();AvatarSeenRequests.Add(Id);
        auto R=MakeShared<FJsonObject>();R->SetStringField(TEXT("request_id"),Id);R->SetStringField(TEXT("status"),TEXT("completed"));
        R->SetStringField(TEXT("reason"),bLightingOnly?TEXT("scenery_updated"):TEXT("pace_updated"));R->SetNumberField(TEXT("step"),0);R->SetNumberField(TEXT("epoch"),AvatarEpoch);
        R->SetObjectField(TEXT("action"),Validated[0]);LastAvatarResult=R;Transmit(Voice,TEXT("avatar-result"),R);SendAvatarState();return true;
    }
    // Validate the WHOLE request before replacing an existing journey.
    CancelAvatarPlan(TEXT("superseded"));AvatarPlan=MoveTemp(Validated);AvatarRequest=Id;AvatarStep=-1;
    if(AvatarSeenRequests.Num()>=128)AvatarSeenRequests.Reset();AvatarSeenRequests.Add(Id);
    AvatarResult(TEXT("accepted"));SendAvatarState();return true;
}
void ALaginaSanctuary::FinishVoiceMotion(bool bSuccess,const FString& Reason)
{
    {TGuardValue<bool> Applying(bApplyingAvatarPlan,true);StopWalking();}
    if(!bSuccess && !AvatarPlan.IsEmpty())
    {
        AvatarResult(TEXT("failed"),Reason);AvatarPlan.Reset();AvatarWait.Empty();AvatarRequest.Empty();++AvatarEpoch;
    }
    AvatarNextState=0;
}
void ALaginaSanctuary::TickAvatarPlan()
{
    const double Now=GetWorld()->GetTimeSeconds();
    if(Now>=AvatarNextState)SendAvatarState();
    if(AvatarPlan.IsEmpty())return;
    if(Tour && Tour->IsActive()){CancelAvatarPlan(TEXT("tour_started"));return;}
    if(!AvatarWait.IsEmpty())
    {
        bool Waiting=false;
        if(AvatarWait==TEXT("go_to") || AvatarWait==TEXT("exit_area"))Waiting=bWalking;
        else if(AvatarWait==TEXT("move"))Waiting=IsVoiceWalking();
        else if(AvatarWait==TEXT("turn") || AvatarWait==TEXT("face") || AvatarWait==TEXT("level_view"))Waiting=bTurningView;
        else if(AvatarWait==TEXT("continuous_turn"))Waiting=!VoiceTurnRate.IsNearlyZero();
        else if(AvatarWait==TEXT("jump"))Waiting=Now-AvatarStepStarted<.3 || Avatar->GetCharacterMovement()->IsFalling();
        if(Waiting)
        {
            // Continuous movement is intentionally unbounded; finite actions get
            // a generous execution timeout in addition to obstacle detection.
            if(Now-AvatarStepStarted>180 && AvatarWait!=TEXT("continuous_turn") &&
                !(AvatarWait==TEXT("move") && VoiceDistanceRemaining<0))FinishVoiceMotion(false,TEXT("blocked"));
            return;
        }
        AvatarWait.Empty();
    }
    if(++AvatarStep>=AvatarPlan.Num())
    {
        --AvatarStep;AvatarResult(TEXT("completed"));AvatarPlan.Reset();AvatarRequest.Empty();return;
    }
    const auto Action=AvatarPlan[AvatarStep];AvatarWait=Action->GetStringField(TEXT("action"));AvatarStepStarted=Now;
    bool Applied=false;
    {TGuardValue<bool> Applying(bApplyingAvatarPlan,true);Applied=ApplyAvatarCommand(Action);}
    if(!Applied){FinishVoiceMotion(false,TEXT("blocked"));return;}
    AvatarResult(TEXT("started"));
    if(AvatarWait==TEXT("stop"))
    {AvatarPlan.SetNum(AvatarStep+1);}
}
