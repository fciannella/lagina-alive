// SPDX-License-Identifier: BSD-2-Clause
#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "LaginaEncounters.generated.h"
class ALaginaSanctuary;
class ALaginaVisitor;
class UPipecatVoiceComponent;

/** One chosen, nearby speaker; tour state and background routines stay separate. */
UCLASS()
class ULaginaEncounters : public UActorComponent
{
    GENERATED_BODY()
public:
    ULaginaEncounters();
    void Initialize(ALaginaSanctuary* World,UPipecatVoiceComponent* InVoice);
    virtual void TickComponent(float Dt,ELevelTick Type,FActorComponentTickFunction* Fn) override;
    ALaginaVisitor* FindCandidate() const;
    ALaginaVisitor* GetPerson() const {return Person;}
    bool Begin(ALaginaVisitor* Who);
    void Toggle();
    void End();
    void Sync();
    bool Handle(const FString& Text);
    UFUNCTION() void ServerMessage(const FString& Json);
    UFUNCTION() void Speaking();
    UFUNCTION() void Silent();
    UFUNCTION() void Listening();
    UFUNCTION() void Thinking();
    UFUNCTION() void Disconnected();
private:
    bool CanReach(ALaginaVisitor* Who,float Distance) const;
    UPROPERTY() TObjectPtr<ALaginaSanctuary> Sanctuary;
    UPROPERTY() TObjectPtr<UPipecatVoiceComponent> Voice;
    UPROPERTY() TObjectPtr<ALaginaVisitor> Person;
    int32 Sequence=0;
    bool bSpeaking=false,bReady=false;
    double NextSync=0;
};
