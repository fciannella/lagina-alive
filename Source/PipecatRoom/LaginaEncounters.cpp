// SPDX-License-Identifier: BSD-2-Clause
#include "LaginaEncounters.h"
#include "LaginaSanctuary.h"
#include "LaginaPopulation.h"
#include "LaginaTour.h"
#include "LaginaCommands.h"
#include "PipecatVoiceComponent.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Serialization/JsonSerializer.h"
#include "Dom/JsonObject.h"

ULaginaEncounters::ULaginaEncounters(){PrimaryComponentTick.bCanEverTick=true;}
void ULaginaEncounters::Initialize(ALaginaSanctuary* World,UPipecatVoiceComponent* InVoice)
{
    Sanctuary=World;Voice=InVoice;
    if(!Voice)return;
    Voice->OnServerMessage.AddDynamic(this,&ULaginaEncounters::ServerMessage);
    Voice->OnBotStartedSpeaking.AddDynamic(this,&ULaginaEncounters::Speaking);
    Voice->OnBotStoppedSpeaking.AddDynamic(this,&ULaginaEncounters::Silent);
    Voice->OnBotInterrupted.AddDynamic(this,&ULaginaEncounters::Silent);
    Voice->OnUserStartedSpeaking.AddDynamic(this,&ULaginaEncounters::Listening);
    Voice->OnUserStoppedSpeaking.AddDynamic(this,&ULaginaEncounters::Thinking);
    Voice->OnDisconnected.AddDynamic(this,&ULaginaEncounters::Disconnected);
}
bool ULaginaEncounters::CanReach(ALaginaVisitor* Who,float Distance) const
{
    auto* Player=UGameplayStatics::GetPlayerCharacter(this,0);
    if(!IsValid(Who) || !Player || FVector::Dist(Player->GetActorLocation(),Who->GetActorLocation())>Distance)return false;
    FHitResult Hit;FCollisionQueryParams Q(SCENE_QUERY_STAT(LaginaConversation),false,Player);Q.AddIgnoredActor(Who);
    return !GetWorld()->LineTraceSingleByChannel(Hit,Player->GetPawnViewLocation(),Who->GetHeadLocation(),ECC_WorldStatic,Q);
}
ALaginaVisitor* ULaginaEncounters::FindCandidate() const
{
    if(Sanctuary->GetTour()->IsActive())return nullptr;
    auto* Player=UGameplayStatics::GetPlayerCharacter(this,0);auto* PC=UGameplayStatics::GetPlayerController(this,0);
    if(!Player || !PC)return nullptr;
    ALaginaVisitor* Best=nullptr;float Score=MAX_flt;
    const FVector Forward=FRotator(0,PC->GetControlRotation().Yaw,0).Vector();
    for(TActorIterator<ALaginaVisitor> It(GetWorld());It;++It)
    {
        auto* Who=*It;if(!CanReach(Who,400))continue;
        const FVector To=Who->GetActorLocation()-Player->GetActorLocation();
        const float Facing=FVector::DotProduct(Forward,To.GetSafeNormal2D());
        if(Facing<.45f)continue;
        const float Rank=To.Size()/(Facing+.4f);
        if(Rank<Score){Score=Rank;Best=Who;}
    }
    return Best;
}
bool ULaginaEncounters::Begin(ALaginaVisitor* Who)
{
    if(Sanctuary->GetTour()->IsActive() || !CanReach(Who,400) || (Voice && !Voice->IsReady()))return false;
    if(Person==Who)return true;
    if(Person)Person->SetConversation(nullptr);
    Person=Who;++Sequence;bSpeaking=false;bReady=!Voice;
    Sanctuary->StopWalking();Person->SetConversation(UGameplayStatics::GetPlayerPawn(this,0));
    if(Voice){Voice->SetPlaybackEnabled(false);Voice->AttachVoiceTo(Person->GetVoiceParent(),Person->GetVoiceSocket());}
    Sanctuary->Status=TEXT("Speaking with ")+Person->GetCast().Name;
    Sync();UE_LOG(LogTemp,Log,TEXT("Lagina encounter started: %s, revision %d"),*Person->GetId(),Sequence);return true;
}
void ULaginaEncounters::Toggle()
{
    if(Person){End();return;}
    if(!Begin(FindCandidate()))Sanctuary->Status=TEXT("Approach and face someone to speak. Finish the guided tour first if it is active.");
}
void ULaginaEncounters::End()
{
    if(!Person)return;
    Person->SetConversation(nullptr);Person=nullptr;bSpeaking=false;bReady=false;++Sequence;
    if(Voice){Voice->SetPlaybackEnabled(false);Voice->AttachVoiceTo(Sanctuary->GetRootComponent());}
    Sync();UE_LOG(LogTemp,Log,TEXT("Lagina encounter ended: revision %d"),Sequence);
}
void ULaginaEncounters::Sync()
{
    if(!Voice || !Voice->IsReady())return;
    auto D=MakeShared<FJsonObject>();D->SetNumberField(TEXT("seq"),Sequence);
    D->SetStringField(TEXT("person"),Person?Person->GetId():TEXT(""));
    FString Json;FJsonSerializer::Serialize(D,TJsonWriterFactory<>::Create(&Json));Voice->SendClientMessage(TEXT("encounter-state"),Json);
    NextSync=GetWorld()->GetTimeSeconds()+2;
}
bool ULaginaEncounters::Handle(const FString& Text)
{
    const FString Words=LaginaCommands::Normalize(Text);
    if(Words==TEXT("talk to this person") || Words==TEXT("talk to someone nearby")){if(!Person)Toggle();return true;}
    if(Words==TEXT("end conversation")){End();return true;}
    return false;
}
void ULaginaEncounters::ServerMessage(const FString& Json)
{
    TSharedPtr<FJsonObject> D;if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),D)||!D)return;
    FString Type;D->TryGetStringField(TEXT("type"),Type);
    if(Type==TEXT("tour-service")){Sync();return;}
    double Seq;FString Id;
    if(Type==TEXT("encounter-ready") && D->TryGetNumberField(TEXT("seq"),Seq) && Seq==Sequence &&
       D->TryGetStringField(TEXT("person"),Id) && Id==(Person?Person->GetId():TEXT("")))
    {if(!bReady && Voice)Voice->SetPlaybackEnabled(true);bReady=true;}
}
void ULaginaEncounters::Speaking(){if(Person && bReady){bSpeaking=true;Person->SetThinking(false);Person->SetHearsPlayer(false);Person->SetListening(nullptr);}}
void ULaginaEncounters::Silent(){bSpeaking=false;if(Person){Person->SetThinking(false);Person->SetConversationVoice(0,false);}}
void ULaginaEncounters::Listening(){if(Person && bReady){bSpeaking=false;Person->SetThinking(false);Person->SetHearsPlayer(true);Person->SetListening(UGameplayStatics::GetPlayerPawn(this,0));}}
void ULaginaEncounters::Thinking(){if(Person && bReady){Person->SetHearsPlayer(false);Person->SetThinking(true);}}
void ULaginaEncounters::Disconnected(){End();}
void ULaginaEncounters::TickComponent(float Dt,ELevelTick Type,FActorComponentTickFunction* Fn)
{
    Super::TickComponent(Dt,Type,Fn);
    if(!Person)return;
    if(Sanctuary->GetTour()->IsActive() || !CanReach(Person,650)){End();return;}
    if(GetWorld()->GetTimeSeconds()>=NextSync)Sync();
    Person->SetConversationVoice(bReady && Voice?Voice->GetBotVoiceLevel():0,bSpeaking && bReady);
}
