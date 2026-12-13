// SPDX-License-Identifier: BSD-2-Clause
#include "LaginaAvatarCommands.h"
#include "Dom/JsonObject.h"

bool ParseLaginaAvatarCommand(const FJsonObject& D,FLaginaAvatarCommand& Out)
{
    FLaginaAvatarCommand C;
    if(!D.TryGetStringField(TEXT("action"),C.Action)) return false;
    TSet<FString> Allowed={TEXT("action"),TEXT("type")};
    auto Allow=[&](std::initializer_list<const TCHAR*> Fields){for(auto F:Fields)Allowed.Add(F);};
    auto Number=[&](const TCHAR* Field,double& Value,double Low,double High)
    {
        return (!D.HasField(Field) || (D.HasTypedField<EJson::Number>(Field) && D.TryGetNumberField(Field,Value))) &&
            FMath::IsFinite(Value) && Value>=Low && Value<=High;
    };
    auto Gait=[&]()
    {
        FString Value=TEXT("walk");
        if(D.HasField(TEXT("gait")) && !D.TryGetStringField(TEXT("gait"),Value))return false;
        C.bRun=Value==TEXT("run");return C.bRun || Value==TEXT("walk");
    };
    auto Mode=[&](std::initializer_list<const TCHAR*> Modes)
    {
        if(!D.TryGetStringField(TEXT("mode"),C.Mode))return false;
        for(auto M:Modes)if(C.Mode==M)return true;
        return false;
    };
    if(C.Action==TEXT("move"))
    {
        Allow({TEXT("direction"),TEXT("gait"),TEXT("distance_m")});FString Direction;
        const TMap<FString,FVector2D> Directions={{TEXT("forward"),{1,0}},{TEXT("backward"),{-1,0}},
            {TEXT("left"),{0,-1}},{TEXT("right"),{0,1}},{TEXT("forward_left"),{1,-1}},
            {TEXT("forward_right"),{1,1}},{TEXT("backward_left"),{-1,-1}},{TEXT("backward_right"),{-1,1}}};
        if(!D.TryGetStringField(TEXT("direction"),Direction) || !Directions.Contains(Direction) || !Gait() ||
           !Number(TEXT("distance_m"),C.DistanceM,0,100) || (C.DistanceM>0 && C.DistanceM<.1))return false;
        C.Direction=Directions[Direction].GetSafeNormal();
    }
    else if(C.Action==TEXT("pace")) {Allow({TEXT("gait")});if(!Gait())return false;}
    else if(C.Action==TEXT("exit_area"))
    {
        Allow({TEXT("scope"),TEXT("gait")});
        if(!D.TryGetStringField(TEXT("scope"),C.Mode) || (C.Mode!=TEXT("room") && C.Mode!=TEXT("building")) || !Gait())return false;
    }
    else if(C.Action==TEXT("turn") || C.Action==TEXT("continuous_turn"))
    {
        Allow({TEXT("yaw"),TEXT("pitch")});const bool bContinuous=C.Action==TEXT("continuous_turn");
        if(!Number(TEXT("yaw"),C.Yaw,bContinuous?-60:-180,bContinuous?60:180) ||
           !Number(TEXT("pitch"),C.Pitch,bContinuous?-60:-75,bContinuous?60:75) || (!C.Yaw && !C.Pitch))return false;
    }
    else if(C.Action==TEXT("go_to") || C.Action==TEXT("face"))
    {
        Allow({TEXT("destination")});
        if(!D.TryGetStringField(TEXT("destination"),C.Destination))return false;
        const TSet<FString> Places={TEXT("temple"),TEXT("altar"),TEXT("entrance"),TEXT("portico"),TEXT("cella"),
            TEXT("east"),TEXT("north"),TEXT("west"),TEXT("south_gate"),TEXT("cella_exit"),TEXT("temple_exit"),
            TEXT("temple_steps"),TEXT("altar_steps"),TEXT("altar_platform"),TEXT("courtyard"),TEXT("entrance_court")};
        if(!Places.Contains(C.Destination))return false;
        if(C.Action==TEXT("go_to")){Allow({TEXT("gait")});if(!Gait())return false;}
    }
    else if(C.Action==TEXT("view"))
    {Allow({TEXT("mode")});if(!Mode({TEXT("first_person"),TEXT("third_person"),TEXT("toggle"),TEXT("map"),TEXT("avatar")}))return false;}
    else if(C.Action==TEXT("lighting"))
    {Allow({TEXT("mode")});if(!Mode({TEXT("day"),TEXT("night"),TEXT("toggle")}))return false;}
    else if(C.Action==TEXT("procession"))
    {Allow({TEXT("mode")});if(!Mode({TEXT("start"),TEXT("pause"),TEXT("resume"),TEXT("stop")}))return false;}
    else if(C.Action==TEXT("place_pomegranate"))
    {
        Allow({TEXT("mode"),TEXT("count")});double Count=1;
        if(!Mode({TEXT("here"),TEXT("there"),TEXT("altar"),TEXT("temple"),TEXT("entrance")}) || !Number(TEXT("count"),Count,1,12) || FMath::FloorToDouble(Count)!=Count)return false;
        C.Index=Count;
    }
    else if(C.Action==TEXT("undo_placement")) {}
    else if(C.Action==TEXT("help"))
    {Allow({TEXT("mode")});if(!Mode({TEXT("show"),TEXT("hide"),TEXT("toggle")}))return false;}
    else if(C.Action==TEXT("pointer"))
    {Allow({TEXT("mode")});if(!Mode({TEXT("release"),TEXT("capture")}))return false;}
    else if(C.Action==TEXT("detail"))
    {
        Allow({TEXT("mode"),TEXT("index")});double Index=0;
        if(!Mode({TEXT("next"),TEXT("previous"),TEXT("index")}) || !Number(TEXT("index"),Index,0,13) || FMath::FloorToDouble(Index)!=Index)return false;
        C.Index=static_cast<int32>(Index);
    }
    else if(C.Action!=TEXT("stop") && C.Action!=TEXT("jump") && C.Action!=TEXT("level_view") && C.Action!=TEXT("stop_looking"))return false;
    for(const auto& Pair:D.Values)if(!Allowed.Contains(FString(*Pair.Key)))return false;
    if(D.HasField(TEXT("type")))
    {FString Type;if(!D.TryGetStringField(TEXT("type"),Type) || Type!=TEXT("avatar-command"))return false;}
    Out=MoveTemp(C);return true;
}
