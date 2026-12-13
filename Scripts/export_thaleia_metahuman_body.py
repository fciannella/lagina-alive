"""Export Thaleia's actual MetaHuman body for offline garment fitting.

Run in the full Unreal Editor. The face rig is not required for body-only
geometry export. These are tailoring references, not the runtime meshes.
"""
from pathlib import Path
import unreal

root = Path(unreal.Paths.project_dir()).resolve()
character = unreal.load_asset('/Game/Lagina/Characters/ThaleiaMetaHuman/Thaleia')
assert character, 'Create the Thaleia MetaHuman character first.'
subsystem = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
already_editing = subsystem.is_object_added_for_editing(character)
if not already_editing:
    assert subsystem.try_add_object_to_edit(character)
try:
    geo = unreal.MetaHumanGeometryExportParams()
    geo.project_path = '/Game/Lagina/Characters/ThaleiaMetaHuman/Tailoring'
    geo.head_skeletal_mesh = False
    geo.body_skeletal_mesh = True
    geo.full_body_skeletal_mesh = False
    geo.overwrite_existing_assets = True
    unreal.MetaHumanCharacterExportBlueprintLibrary.export_geometry(character, geo)
    mesh = unreal.load_asset(geo.project_path + '/Thaleia_Body')
    assert mesh, 'MetaHuman body export failed.'
    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    target = root / 'ArtSource/ThaleiaMetaHuman/ThaleiaBody.fbx'
    target.parent.mkdir(parents=True, exist_ok=True)
    task = unreal.AssetExportTask()
    task.object = mesh
    task.filename = str(target)
    task.automated = True
    task.prompt = False
    task.replace_identical = True
    task.exporter = unreal.SkeletalMeshExporterFBX()
    task.options = unreal.FbxExportOption()
    task.options.level_of_detail = False
    task.options.bake_material_inputs = unreal.FbxMaterialBakeMode.DISABLED
    assert unreal.Exporter.run_asset_export_task(task)
    unreal.log('THALEIA METAHUMAN BODY EXPORTED: ' + str(target))
finally:
    if not already_editing:
        subsystem.remove_object_to_edit(character)
