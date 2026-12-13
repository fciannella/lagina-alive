// SPDX-License-Identifier: BSD-2-Clause
#if WITH_DEV_AUTOMATION_TESTS
#include "../LaginaSanctuary.h"
#include "../LaginaTour.h"
#include "../RoomCharacter.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputKeyEventArgs.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"

// Use the template pawn's real movement mappings. In particular, arrow keys
// must leave follow mode before its near-stop speed limit affects manual input.
class FLaginaManualTakeover final : public IAutomationLatentCommand
{
public:
    explicit FLaginaManualTakeover(FAutomationTestBase* InTest):Test(InTest){}
    bool Update() override
    {
        UWorld* World=nullptr;
        for(const FWorldContext& C:GEngine->GetWorldContexts())
            if(C.WorldType==EWorldType::Game || C.WorldType==EWorldType::PIE) {World=C.World();break;}
        if(!World || World->GetTimeSeconds()<10)
        {
            if(FPlatformTime::Seconds()-Started>75) {Test->AddError(TEXT("No ready game world"));return true;}
            return false;
        }
        TActorIterator<ALaginaSanctuary> It(World);
        auto* P=UGameplayStatics::GetPlayerCharacter(World,0);
        auto* PC=UGameplayStatics::GetPlayerController(World,0);
        auto* Viewport=World->GetGameViewport();
        if(!It || !P || !PC || !Viewport || !It->GetTour()) {Test->AddError(TEXT("Missing takeover-test dependencies"));return true;}
        auto* Tour=It->GetTour();
        const double Now=World->GetTimeSeconds();
        if(Now<Next) return false;
        auto KeyEvent=[&](EInputEvent Event)
        {
            PC->InputKey(FInputKeyEventArgs(Viewport->Viewport,INPUTDEVICEID_NONE,Keys[Case],Event,FPlatformTime::Cycles64()));
        };
        if(Stage==0)
        {
            OriginalSpeed=P->GetCharacterMovement()->MaxWalkSpeed;
            bIgnoredInput=Viewport->IgnoreInput();Viewport->SetIgnoreInput(true);
            It->StopWalking();PC->FlushPressedKeys();Tour->Start();
            if(!Tour->GetGuide()) {Test->AddError(TEXT("No guide"));Viewport->SetIgnoreInput(bIgnoredInput);return true;}
            Tour->GetGuide()->GetCharacterMovement()->MaxWalkSpeed=0;
            Stage=1;
        }
        if(Stage==1)
        {
            Tour->Follow(false);Tour->Silent();
            // Clear court, away from steps and walls; every direction has room.
            P->SetActorLocation(FVector(4500,2000,100),false,nullptr,ETeleportType::TeleportPhysics);
            P->GetCharacterMovement()->StopMovementImmediately();
            PC->SetControlRotation(FRotator(0,-90,0));
            // A diagonal offset keeps her capsule out of all four test paths.
            Tour->GetGuide()->SetActorLocation(FVector(4627,1873,100),false,nullptr,ETeleportType::TeleportPhysics);
            Tour->Visit(TEXT("altar"));Tour->Follow(true);
            Stage=2;Next=Now+.35;return false;
        }
        if(Stage==2)
        {
            Test->TestTrue(TEXT("Follow slowed the visitor near the stationary guide"),P->GetCharacterMovement()->MaxWalkSpeed<20);
            // Takeover must work while walking, paused, and answering a question.
            if(Case%3==1) Tour->Pause();
            if(Case%3==2) Tour->Speaking();
            KeyEvent(IE_Pressed);Stage=3;Next=Now+.6;return false;
        }
        const FString Name=Keys[Case].ToString();
        Test->TestFalse(*FString::Printf(TEXT("%s exits automatic following"),*Name),Tour->IsFollowing());
        Test->TestEqual(*FString::Printf(TEXT("%s restores the normal speed limit"),*Name),P->GetCharacterMovement()->MaxWalkSpeed,OriginalSpeed);
        Test->TestTrue(*FString::Printf(TEXT("%s actually moves at normal walking speed"),*Name),P->GetVelocity().Size2D()>OriginalSpeed*.8f);
        Test->AddInfo(FString::Printf(TEXT("%s takeover: following=%d, limit=%.1f cm/s, actual=%.1f cm/s"),
            *Name,Tour->IsFollowing(),P->GetCharacterMovement()->MaxWalkSpeed,P->GetVelocity().Size2D()));
        KeyEvent(IE_Released);
        if(++Case==UE_ARRAY_COUNT(Keys))
        {
            Tour->Silent();Tour->End();Viewport->SetIgnoreInput(bIgnoredInput);
            P->GetCharacterMovement()->StopMovementImmediately();
            P->SetActorLocation(It->PlayerStart,false,nullptr,ETeleportType::TeleportPhysics);
            PC->SetControlRotation(FRotator(0,It->StartYaw,0));
            return true;
        }
        Stage=1;Next=Now+.2;return false;
    }
private:
    FAutomationTestBase* Test;
    const FKey Keys[8]={EKeys::W,EKeys::A,EKeys::S,EKeys::D,EKeys::Up,EKeys::Left,EKeys::Down,EKeys::Right};
    int32 Stage=0,Case=0;
    double Started=FPlatformTime::Seconds(),Next=0;
    float OriginalSpeed=0;
    bool bIgnoredInput=false;
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLaginaManualTakeoverTest,"Lagina.Tour.ManualTakeover",
    (EAutomationTestFlags::EditorContext|EAutomationTestFlags::ClientContext)|EAutomationTestFlags::EngineFilter)
bool FLaginaManualTakeoverTest::RunTest(const FString&)
{
    FAutomationTestFramework::Get().EnqueueLatentCommand(MakeShared<FLaginaManualTakeover>(this));return true;
}
#endif
