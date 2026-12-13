//
// Copyright (c) 2026, Daily
//
// SPDX-License-Identifier: BSD-2-Clause
//

using UnrealBuildTool;

public class PipecatRoomEditorTarget : TargetRules
{
	public PipecatRoomEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V7;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_8;
		ExtraModuleNames.Add("PipecatRoom");
		if (Target.Platform == UnrealTargetPlatform.Mac)
		{
			PreBuildSteps.Add("bash \"$(ProjectDir)/Plugins/Pipecat/ThirdParty/build-mac-microphone.sh\"");
		}
	}
}
