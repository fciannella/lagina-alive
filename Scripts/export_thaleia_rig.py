"""Export the existing animation-compatible reference for Thaleia's human mesh."""
from pathlib import Path
import unreal

root = Path(unreal.Paths.project_dir()) / "ArtSource/Thaleia"
root.mkdir(parents=True, exist_ok=True)
task = unreal.AssetExportTask()
task.object = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple")
task.filename = str(root / "QuinnReference.fbx")
task.automated = True
task.prompt = False
task.replace_identical = True
task.exporter = unreal.SkeletalMeshExporterFBX()
task.options = unreal.FbxExportOption()
task.options.set_editor_property("level_of_detail", False)
task.options.set_editor_property("bake_material_inputs", unreal.FbxMaterialBakeMode.DISABLED)
assert unreal.Exporter.run_asset_export_task(task)
unreal.log("THALEIA REFERENCE EXPORTED")
