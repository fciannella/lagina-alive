"""Inspect the installed MetaHuman tools and create a local working character."""
from pathlib import Path
import json
import unreal

out = Path(unreal.Paths.project_dir()) / "ArtSource/ThaleiaMetaHuman"
out.mkdir(parents=True, exist_ok=True)
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
api = unreal.AssetToolsHelpers.get_asset_tools()
ss = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
report = {"subsystem": [x for x in dir(ss) if not x.startswith("_")]}
for name in ["Ada", "Jelena", "Celeste", "Vivian"]:
    preset = unreal.load_asset("/MetaHumanCharacter/Optional/Presets/" + name)
    report[name] = {"class": str(preset.get_class()), "methods": [x for x in dir(preset) if not x.startswith("_")]}
    if name == "Ada":
        dest = "/Game/Lagina/Characters/ThaleiaMetaHuman/Thaleia"
        character = unreal.load_asset(dest) if assets.does_asset_exist(dest) else api.duplicate_asset("Thaleia", "/Game/Lagina/Characters/ThaleiaMetaHuman", preset)
        assert character
        assets.save_loaded_asset(character)
        report["character"] = character.get_path_name()
        for key in ["skin_settings", "body_settings", "eyes_settings", "preview_material_type", "internal_collection"]:
            try:
                report[key] = str(character.get_editor_property(key))
            except Exception as e:
                report[key] = str(e)
report["classes"] = [x for x in dir(unreal) if any(k in x for k in ["MetaHumanCharacter", "Thumbnail", "IKRetarget", "RetargetPose"])]
(out / "api-probe.json").write_text(json.dumps(report, indent=2))
unreal.log("THALEIA METAHUMAN PROBE COMPLETE")
