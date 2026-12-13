// SPDX-License-Identifier: BSD-2-Clause
#pragma once

#include "CoreMinimal.h"

enum class ELaginaCommand : uint8
{
    None, Stop, FirstPerson, ThirdPerson, SwitchView, Forward, Backward,
    Left, Right, TurnLeft, TurnRight, TurnAround, LookUp, LookDown, LookAhead,
    Map, ReturnToAvatar
};

namespace LaginaCommands
{
FString Normalize(const FString& Text);
bool IsNegated(const FString& Normalized);
ELaginaCommand Parse(const FString& Text);
}
