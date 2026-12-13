"""Import original ceremonial props and PBR fruit, leaving existing assets alone."""
from pathlib import Path
import os
import unreal
ROOT=Path(unreal.Paths.project_dir())/'ArtSource/Ceremony'
DEST='/Game/Lagina/Ceremony'
api=unreal.AssetToolsHelpers.get_asset_tools();edit=unreal.MaterialEditingLibrary
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
unreal.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
textures={}
for kind in ['Color','Roughness','Normal']:
    task=unreal.AssetImportTask();task.filename=str(ROOT/('T_PomegranateRindGenerated.png' if kind=='Color' else f'T_Pomegranate{kind}.png'))
    task.destination_path=DEST+'/Textures';task.destination_name=f'T_Pomegranate{kind}'
    task.automated=True;task.replace_existing=True;task.save=True;api.import_asset_tasks([task])
    tex=unreal.load_asset(task.destination_path+'/'+task.destination_name);assert tex
    tex.set_editor_property('srgb',kind=='Color')
    if kind=='Normal':tex.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_NORMALMAP)
    if kind=='Roughness':tex.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_MASKS)
    assets.save_loaded_asset(tex);textures[kind]=tex

def make(name,color,rough,metal=0,fabric=False,rind=False):
    path=DEST+'/'+name
    mat=unreal.load_asset(path) if assets.does_asset_exist(path) else api.create_asset(name,DEST,unreal.Material,unreal.MaterialFactoryNew())
    edit.delete_all_material_expressions(mat);mat.set_editor_property('used_with_skeletal_mesh',True)
    mat.set_editor_property('two_sided',True)
    def node(cls):return edit.create_material_expression(mat,cls)
    def scalar(val,prop):
        n=node(unreal.MaterialExpressionConstant);n.set_editor_property('r',val);edit.connect_material_property(n,'',prop)
    c=node(unreal.MaterialExpressionConstant3Vector);c.set_editor_property('constant',unreal.LinearColor(*color))
    edit.connect_material_property(c,'',unreal.MaterialProperty.MP_BASE_COLOR)
    scalar(rough,unreal.MaterialProperty.MP_ROUGHNESS);scalar(metal,unreal.MaterialProperty.MP_METALLIC)
    scalar(.35 if rind else .25,unreal.MaterialProperty.MP_SPECULAR)
    if rind:
        for kind,prop in [('Color',unreal.MaterialProperty.MP_BASE_COLOR),('Roughness',unreal.MaterialProperty.MP_ROUGHNESS),('Normal',unreal.MaterialProperty.MP_NORMAL)]:
            tex=node(unreal.MaterialExpressionTextureSample);tex.set_editor_property('texture',textures[kind])
            tex.set_editor_property('sampler_type',{'Color':unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,'Roughness':unreal.MaterialSamplerType.SAMPLERTYPE_MASKS,'Normal':unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL}[kind])
            edit.connect_material_property(tex,'RGB' if kind!='Roughness' else 'R',prop)
    if fabric:
        uv=node(unreal.MaterialExpressionTextureCoordinate);uv.set_editor_property('u_tiling',32.);uv.set_editor_property('v_tiling',42.)
        tex=node(unreal.MaterialExpressionTextureSample);tex.set_editor_property('texture',unreal.load_asset('/Game/Lagina/Population/Fabric/T_LaginaFabricNormal'))
        tex.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        edit.connect_material_expressions(uv,'',tex,'UVs');edit.connect_material_property(tex,'RGB',unreal.MaterialProperty.MP_NORMAL)
    edit.recompile_material(mat);assets.save_loaded_asset(mat);return mat
mats={
    'PomegranateRind':make('M_Pomegranate',(.4,.02,.03),.36,rind=True),
    'PomegranateCalyx':make('M_PomegranateCalyx',(.24,.065,.018),.75),
    'TorchWood':make('M_TorchWood',(.08,.032,.012),.82),
    'CeremonialBronze':make('M_CeremonialBronze',(.42,.23,.075),.32,.85),
    'CharredLinen':make('M_CharredLinen',(.025,.012,.005),.96),
}
make('M_ProcessionIvory',(.84,.79,.66),.85,fabric=True)
make('M_ProcessionPurple',(.15,.025,.065),.88,fabric=True)
for file in ROOT.glob('SM_*.fbx'):
    options=unreal.FbxImportUI();options.import_mesh=True;options.import_as_skeletal=False
    options.import_materials=False;options.import_textures=False;options.automated_import_should_detect_type=False
    options.mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH
    data=options.static_mesh_import_data;data.combine_meshes=True;data.auto_generate_collision=True
    data.generate_lightmap_u_vs=False;data.normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task=unreal.AssetImportTask();task.filename=str(file);task.destination_path=DEST;task.destination_name=file.stem
    task.automated=True;task.replace_existing=True;task.save=True;task.options=options;task.factory=unreal.FbxFactory()
    api.import_asset_tasks([task]);mesh=unreal.load_asset(DEST+'/'+file.stem);assert mesh
    for i,slot in enumerate(mesh.static_materials):
        name=str(slot.get_editor_property('imported_material_slot_name'))
        key=next((k for k in mats if name.startswith(k)),None);assert key,(name,file)
        mesh.set_material(i,mats[key])
    assets.save_loaded_asset(mesh)
for name in ([] if os.environ.get('LAGINA_CEREMONY_PROPS_ONLY') else ['RobedMan','ElderMan','VisitorWoman','Attendant']):
    options=unreal.FbxImportUI();options.import_mesh=True;options.import_as_skeletal=True
    options.automated_import_should_detect_type=False;options.mesh_type_to_import=unreal.FBXImportType.FBXIT_SKELETAL_MESH
    options.skeleton=unreal.load_asset('/Game/Characters/Mannequins/Meshes/SK_Mannequin')
    options.create_physics_asset=False;options.import_animations=False;options.import_materials=False;options.import_textures=False
    data=options.skeletal_mesh_import_data
    for key,value in [('import_morph_targets',True),('update_skeleton_reference_pose',False),('use_t0_as_ref_pose',False),('import_meshes_in_bone_hierarchy',True),('convert_scene',True),('convert_scene_unit',True)]:data.set_editor_property(key,value)
    data.normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task=unreal.AssetImportTask();task.filename=str(ROOT/'People'/f'SK_Ceremony{name}.fbx');task.destination_path=DEST+'/People';task.destination_name=f'SK_Ceremony{name}'
    task.automated=True;task.replace_existing=True;task.save=True;task.options=options
    api.import_asset_tasks([task]);mesh=unreal.load_asset(task.destination_path+'/'+task.destination_name);assert mesh
    slots=list(mesh.materials)
    for i,slot in enumerate(slots):
        imported=str(slot.get_editor_property('imported_material_slot_name'))
        mat=unreal.load_asset(f'/Game/Lagina/Population/{name}/Materials/{imported}');assert mat,(name,imported)
        slot.set_editor_property('material_interface',mat);slots[i]=slot
    mesh.set_editor_property('materials',slots);assets.save_loaded_asset(mesh)
unreal.log('CEREMONY IMPORT COMPLETE')
