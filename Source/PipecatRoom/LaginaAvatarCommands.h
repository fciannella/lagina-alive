// SPDX-License-Identifier: BSD-2-Clause
#pragma once
#include "CoreMinimal.h"
class FJsonObject;

struct FLaginaAvatarCommand
{
    FString Action,Mode,Destination;
    FVector2D Direction=FVector2D::ZeroVector;
    bool bRun=false;
    double DistanceM=0,Yaw=0,Pitch=0;
    int32 Index=0;
};

// Shared wire contract with bot/avatar_controls.py. Validate before changing
// position, speed, camera or input mode; never execute arbitrary console text.
bool ParseLaginaAvatarCommand(const FJsonObject& Data,FLaginaAvatarCommand& Out);
