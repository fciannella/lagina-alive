"""Import the human guide and explicitly build skin, hair and cloth materials."""
import json, os
from pathlib import Path
import unreal
PROFILE=json.loads(os.environ.get('LAGINA_HUMAN_PROFILE','{}'))
NAME=PROFILE.get('name','Thaleia')
ROOT=Path(unreal.Paths.project_dir())/'ArtSource'/('Population/'+NAME if PROFILE else 'Thaleia')
DEST='/Game/Lagina/Population/'+NAME if PROFILE else '/Game/Lagina/Characters/Thaleia'
assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
api=unreal.AssetToolsHelpers.get_asset_tools()
edit=unreal.MaterialEditingLibrary
# Use the FBX importer with an explicit existing skeleton and morphs.
unreal.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
if not os.environ.get('THALEIA_MATERIALS_ONLY'):
    # Background meshes have no editor references; rebuild their slot layout from FBX.
    # Reimport otherwise retains stale slots after renaming source materials.
    if (PROFILE or os.environ.get('THALEIA_REBUILD_MESH')) and assets.does_asset_exist(DEST+'/SK_'+NAME):
        assert assets.delete_asset(DEST+'/SK_'+NAME)
    options=unreal.FbxImportUI()
    options.set_editor_property('import_mesh',True)
    options.set_editor_property('import_as_skeletal',True)
    options.set_editor_property('mesh_type_to_import',unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    options.set_editor_property('automated_import_should_detect_type',False)
    options.set_editor_property('skeleton',unreal.load_asset('/Game/Characters/Mannequins/Meshes/SK_Mannequin'))
    options.set_editor_property('create_physics_asset',False)
    options.set_editor_property('import_animations',False)
    options.set_editor_property('import_materials',False)
    options.set_editor_property('import_textures',False)
    data=options.get_editor_property('skeletal_mesh_import_data')
    for name,value in [('import_morph_targets',True),('update_skeleton_reference_pose',False),('use_t0_as_ref_pose',False),('import_meshes_in_bone_hierarchy',True),('convert_scene',True),('convert_scene_unit',True)]:data.set_editor_property(name,value)
    data.set_editor_property('normal_import_method',unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    task=unreal.AssetImportTask();task.filename=str(ROOT/(NAME+'.fbx'));task.destination_path=DEST;task.destination_name='SK_'+NAME
    task.automated=True;task.replace_existing=True;task.save=True;task.options=options
    api.import_asset_tasks([task])
    mesh=unreal.load_asset(DEST+'/SK_'+NAME)
    assert mesh,'Human mesh import failed'
    assert mesh.skeleton==options.skeleton,'Human mesh must retain the existing animation skeleton'
else:
    mesh=unreal.load_asset(DEST+'/SK_'+NAME)
unreal.log('THALEIA MORPHS '+str([m.get_name() for m in mesh.get_editor_property('morph_targets')]))
textures={}
for path in (ROOT/'Textures').glob('*.png'):
    task=unreal.AssetImportTask();task.filename=str(path);task.destination_path=DEST+'/Textures';task.destination_name=path.stem
    task.automated=True;task.replace_existing=True;task.save=True
    api.import_asset_tasks([task]);textures[path.name]=unreal.load_asset(DEST+'/Textures/'+path.stem)
fabric={}
for kind in ['Color','Normal']:
    name='T_LaginaFabric'+kind;path='/Game/Lagina/Population/Fabric/'+name
    tex=unreal.load_asset(path) if assets.does_asset_exist(path) else None
    if not tex or os.environ.get('LAGINA_REFRESH_FABRIC'):
        t=unreal.AssetImportTask();t.filename=str(Path(unreal.Paths.project_dir())/'ArtSource/Population/Fabric'/(name+'.png'))
        t.destination_path='/Game/Lagina/Population/Fabric';t.destination_name=name;t.automated=True;t.save=True
        api.import_asset_tasks([t]);tex=unreal.load_asset(path)
    assert tex,'Missing shared fabric '+kind
    if kind=='Normal':
        tex.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property('srgb',False)
    assets.save_loaded_asset(tex);fabric[kind]=tex
os.environ.pop('LAGINA_REFRESH_FABRIC',None)
def node(mat,cls):return edit.create_material_expression(mat,cls)
def value(mat,n,property):
    p=node(mat,unreal.MaterialExpressionConstant);p.set_editor_property('r',n);edit.connect_material_property(p,'',property)
manifest={row['material']:row for row in json.loads((ROOT/'materials.json').read_text())}
materials={}
for name,row in manifest.items():
    path=DEST+'/Materials/'+name
    mat=unreal.load_asset(path) if assets.does_asset_exist(path) else api.create_asset(name,DEST+'/Materials',unreal.Material,unreal.MaterialFactoryNew())
    assert mat, f'Cannot create material {path}'
    edit.delete_all_material_expressions(mat)
    mat.set_editor_property('used_with_skeletal_mesh',True);mat.set_editor_property('used_with_morph_targets',True)
    mat.set_editor_property('two_sided',True)
    if row['textures']:
        tex=node(mat,unreal.MaterialExpressionTextureSample);tex.set_editor_property('texture',textures[row['textures'][0]])
        if PROFILE.get('beard')=='grey' and 'short01' in name:
            grey=node(mat,unreal.MaterialExpressionDesaturation)
            assert edit.connect_material_expressions(tex,'RGB',grey,'')
            amount=node(mat,unreal.MaterialExpressionConstant);amount.set_editor_property('r',.9)
            assert edit.connect_material_expressions(amount,'',grey,'Fraction')
            add=node(mat,unreal.MaterialExpressionAdd);add.set_editor_property('const_b',.18)
            edit.connect_material_expressions(grey,'',add,'A');edit.connect_material_property(add,'',unreal.MaterialProperty.MP_BASE_COLOR)
        else:edit.connect_material_property(tex,'RGB',unreal.MaterialProperty.MP_BASE_COLOR)
        if any(h in name.lower() for h in ['ponytail','eyebrow','short01','short03','braid01','afro01']):
            mat.set_editor_property('blend_mode',unreal.BlendMode.BLEND_MASKED)
            mat.set_editor_property('opacity_mask_clip_value',.35)
            edit.connect_material_property(tex,'A',unreal.MaterialProperty.MP_OPACITY_MASK)
        value(mat,.72 if 'Thaleia_Thaleia' in name else .6,unreal.MaterialProperty.MP_ROUGHNESS)
        value(mat,.3,unreal.MaterialProperty.MP_SPECULAR)
    else:
        color=row.get('color') or {'M_Thaleia_Linen':(.69,.59,.39),'M_Thaleia_WovenTeal':(.025,.15,.14),'M_Thaleia_Bronze':(.36,.20,.065)}[name]
        if name in ['M_Thaleia_Linen','M_Thaleia_Mantle']:
            uv=node(mat,unreal.MaterialExpressionTextureCoordinate)
            custom=node(mat,unreal.MaterialExpressionCustom)
            custom.set_editor_property('code','float edge=min(UV.y,1-UV.y); float band=1-smoothstep(.010,.013,edge); float accent=1-smoothstep(.001,.002,abs(edge-.022)); return lerp(ClothColor,TrimColor,max(band,accent*.6))*Weave;')
            custom.set_editor_property('output_type',unreal.CustomMaterialOutputType.CMOT_FLOAT3)
            pins=[]
            for pin in ['UV','ClothColor','TrimColor','Weave']:
                inp=unreal.CustomInput();inp.set_editor_property('input_name',pin);pins.append(inp)
            custom.set_editor_property('inputs',pins)
            assert edit.connect_material_expressions(uv,'',custom,'UV')
            trim=(.035,.105,.10) if name=='M_Thaleia_Linen' else (.055,.095,.09)
            for pin,rgb in [('ClothColor',color),('TrimColor',trim)]:
                c=node(mat,unreal.MaterialExpressionVectorParameter);c.set_editor_property('parameter_name',pin);c.set_editor_property('default_value',unreal.LinearColor(*rgb))
                assert edit.connect_material_expressions(c,'',custom,pin)
            weave_uv=node(mat,unreal.MaterialExpressionTextureCoordinate)
            weave_uv.set_editor_property('u_tiling',24.);weave_uv.set_editor_property('v_tiling',32.)
            for kind in ['Color','Normal']:
                t=node(mat,unreal.MaterialExpressionTextureSample);t.set_editor_property('texture',fabric[kind])
                assert edit.connect_material_expressions(weave_uv,'',t,'UVs')
                if kind=='Normal':
                    t.set_editor_property('sampler_type',unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
                    assert edit.connect_material_property(t,'RGB',unreal.MaterialProperty.MP_NORMAL)
                else:assert edit.connect_material_expressions(t,'R',custom,'Weave')
            assert edit.connect_material_property(custom,'',unreal.MaterialProperty.MP_BASE_COLOR)
            value(mat,.18,unreal.MaterialProperty.MP_SPECULAR)
        elif name=='M_Thaleia_Beard':
            pos=node(mat,unreal.MaterialExpressionPreSkinnedPosition);varying=node(mat,unreal.MaterialExpressionVertexInterpolator)
            edit.connect_material_expressions(pos,'',varying,'VS')
            custom=node(mat,unreal.MaterialExpressionCustom);custom.set_editor_property('output_type',unreal.CustomMaterialOutputType.CMOT_FLOAT3)
            rgb=','.join(str(round(c,4)) for c in color)
            custom.set_editor_property('code',f'float h=frac(sin(dot(floor(P*7),float3(17,31,47)))*43458.13);return float3({rgb})*lerp(.45,1.7,h);')
            inp=unreal.CustomInput();inp.set_editor_property('input_name','P');custom.set_editor_property('inputs',[inp])
            edit.connect_material_expressions(varying,'',custom,'P');edit.connect_material_property(custom,'',unreal.MaterialProperty.MP_BASE_COLOR)
        else:
            c=node(mat,unreal.MaterialExpressionConstant3Vector);c.set_editor_property('constant',unreal.LinearColor(*color))
            edit.connect_material_property(c,'',unreal.MaterialProperty.MP_BASE_COLOR)
        value(mat,(.92 if name in ['M_Thaleia_Linen','M_Thaleia_Mantle'] else .8) if name!='M_Thaleia_Bronze' else .35,unreal.MaterialProperty.MP_ROUGHNESS)
        value(mat,.7 if name=='M_Thaleia_Bronze' else 0,unreal.MaterialProperty.MP_METALLIC)
    edit.recompile_material(mat);materials[name]=mat
slots=mesh.get_editor_property('materials')
for index,slot in enumerate(slots):
    name=str(slot.get_editor_property('imported_material_slot_name'))
    assert name in materials, f'Unknown material slot {name}'
    slot.set_editor_property('material_interface',materials[name])
    # Unreal's Python array yields struct values; write each edited value back.
    slots[index]=slot
mesh.set_editor_property('materials',slots)
assert all(slot.get_editor_property('material_interface') == materials[str(slot.get_editor_property('imported_material_slot_name'))]
           for slot in mesh.get_editor_property('materials'))
assets.save_directory(DEST,only_if_is_dirty=False,recursive=True)
unreal.log('THALEIA IMPORT COMPLETE '+str(mesh.get_bounds()))
