// Copyright Epic Games, Inc. All Rights Reserved.

using UnrealBuildTool;

public class Plugin_BaseShowcaseMap : ModuleRules
{
	public Plugin_BaseShowcaseMap(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = ModuleRules.PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(
			new string[]
			{
				"Core",
				"CoreUObject",
				"Engine",
			});

		PrivateDependencyModuleNames.AddRange(
			new string[]
			{
				"UnrealEd",      // GUnrealEd / FTemplateMapInfo
				"Projects",      // IPluginManager
				"Slate",
				"SlateCore",
			});
	}
}
