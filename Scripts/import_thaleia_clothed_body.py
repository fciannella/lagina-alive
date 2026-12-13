"""Import garment-covered body geometry, keeping the assembled skin materials."""
from pathlib import Path
import unreal

root = Path(unreal.Paths.project_dir()).resolve()
dest = '/Game/Lagina/Characters/ThaleiaMetaHuman/Wardrobe'
body = unreal.load_asset('/Game/MetaHumans/Thaleia/Body/SKM_Thaleia_BodyMesh')
assert body
unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
options = unreal.FbxImportUI()
options.import_mesh = True
options.import_as_skeletal = True
options.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
options.automated_import_should_detect_type = False
options.skeleton = body.skeleton
options.create_physics_asset = False
options.import_animations = False
options.import_materials = False
options.import_textures = False
data = options.skeletal_mesh_import_data
for key, value in [('update_skeleton_reference_pose',False), ('use_t0_as_ref_pose',False),
                   ('import_meshes_in_bone_hierarchy',True), ('convert_scene',True),
                   ('convert_scene_unit',True), ('normal_import_method',unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)]:
    data.set_editor_property(key,value)
task = unreal.AssetImportTask()
task.filename = str(root / 'ArtSource/ThaleiaMetaHuman/ThaleiaClothedBody.fbx')
task.destination_path = dest
task.destination_name = 'SK_ThaleiaClothedBody'
task.automated = True
task.replace_existing = True
task.save = True
task.options = options
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
mesh = unreal.load_asset(dest + '/SK_ThaleiaClothedBody')
assert mesh and mesh.skeleton == body.skeleton
slots = list(mesh.materials)
assert len(slots) == len(body.materials), 'Body material slots changed during fitting.'
for slot, source in zip(slots,body.materials):
    slot.set_editor_property('material_interface',source.material_interface)
mesh.set_editor_property('materials',slots)
unreal.EditorAssetLibrary.save_loaded_asset(mesh,only_if_is_dirty=False)
unreal.log('THALEIA CLOTHED BODY IMPORTED')
