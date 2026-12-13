"""Import the fitted costume onto MetaHuman's existing skeleton and PBR fabrics."""
from pathlib import Path
import json
import unreal

root=Path(unreal.Paths.project_dir()).resolve()
dest='/Game/Lagina/Characters/ThaleiaMetaHuman/Wardrobe'
api=unreal.AssetToolsHelpers.get_asset_tools()
edit=unreal.MaterialEditingLibrary
body=unreal.load_asset('/Game/MetaHumans/Thaleia/Body/SKM_Thaleia_BodyMesh') if unreal.EditorAssetLibrary.does_asset_exist('/Game/MetaHumans/Thaleia/Body/SKM_Thaleia_BodyMesh') else unreal.load_asset('/Game/MetaHumans/Thaleia/Body/SKM_Thaleia_AdaDraft_BodyMesh')
assert body
unreal.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
options=unreal.FbxImportUI()
options.import_mesh=True;options.import_as_skeletal=True
options.mesh_type_to_import=unreal.FBXImportType.FBXIT_SKELETAL_MESH
options.automated_import_should_detect_type=False
options.skeleton=body.skeleton
options.create_physics_asset=False;options.import_animations=False
options.import_materials=False;options.import_textures=False
data=options.skeletal_mesh_import_data
for key,value in [('update_skeleton_reference_pose',False),('use_t0_as_ref_pose',False),('import_meshes_in_bone_hierarchy',True),('convert_scene',True),('convert_scene_unit',True),('normal_import_method',unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)]:
    data.set_editor_property(key,value)
task=unreal.AssetImportTask()
task.filename=str(root/'ArtSource/ThaleiaMetaHuman/ThaleiaCostume.fbx')
task.destination_path=dest;task.destination_name='SK_ThaleiaCostume'
task.automated=True;task.replace_existing=True;task.save=True;task.options=options
api.import_asset_tasks([task])
mesh=unreal.load_asset(dest+'/SK_ThaleiaCostume')
assert mesh and mesh.skeleton==body.skeleton, 'Costume must use the assembled body skeleton.'
fabric=unreal.load_asset('/Game/Lagina/Population/Fabric/T_LaginaFabricNormal')
assert fabric
palette={
    'Ivory_linen':((.80,.76,.66),.86,0),
    'Deep_teal_wool':((.014,.060,.065),.91,0),
    'Warm_leather':((.085,.043,.018),.72,0),
    'Aged_bronze':((.34,.19,.065),.36,.75),
}
materials={}
for key,(color,roughness,metal) in palette.items():
    path=dest+'/Materials/M_'+key
    mat=unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else api.create_asset('M_'+key,dest+'/Materials',unreal.Material,unreal.MaterialFactoryNew())
    edit.delete_all_material_expressions(mat)
    mat.set_editor_property('used_with_skeletal_mesh',True)
    mat.set_editor_property('two_sided',True)
    def node(cls):return edit.create_material_expression(mat,cls)
    rgb=node(unreal.MaterialExpressionConstant3Vector);rgb.set_editor_property('constant',unreal.LinearColor(*color))
    edit.connect_material_property(rgb,'',unreal.MaterialProperty.MP_BASE_COLOR)
    for value,prop in [(roughness,unreal.MaterialProperty.MP_ROUGHNESS),(metal,unreal.MaterialProperty.MP_METALLIC),(.22,unreal.MaterialProperty.MP_SPECULAR)]:
        n=node(unreal.MaterialExpressionConstant);n.set_editor_property('r',value);edit.connect_material_property(n,'',prop)
    if key in ['Ivory_linen','Deep_teal_wool']:
        uv=node(unreal.MaterialExpressionTextureCoordinate);uv.set_editor_property('u_tiling',32.);uv.set_editor_property('v_tiling',42.)
        tex=node(unreal.MaterialExpressionTextureSample);tex.set_editor_property('texture',fabric)
        tex.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        edit.connect_material_expressions(uv,'',tex,'UVs')
        edit.connect_material_property(tex,'RGB',unreal.MaterialProperty.MP_NORMAL)
    edit.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    materials[key]=mat
slots=list(mesh.materials)
report=[]
for slot in slots:
    name=str(slot.get_editor_property('imported_material_slot_name')).replace(' ','_')
    key=next((k for k in palette if name.startswith(k)),None)
    assert key, 'Unrecognized costume material: '+name
    slot.set_editor_property('material_interface',materials[key])
    report.append({'slot':name,'material':materials[key].get_path_name()})
mesh.set_editor_property('materials',slots)
unreal.EditorAssetLibrary.save_loaded_asset(mesh,only_if_is_dirty=False)
(root/'ArtSource/ThaleiaMetaHuman/costume-import.json').write_text(json.dumps(report,indent=2))
unreal.log('THALEIA METAHUMAN COSTUME IMPORT COMPLETE')
