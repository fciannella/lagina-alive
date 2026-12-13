"""Import population meshes, clips and materials. Run in Unreal with rendering enabled."""
import json, os, runpy
from pathlib import Path
import unreal
ROOT=Path(unreal.Paths.project_dir());SOURCE=ROOT/'ArtSource/Population'
api=unreal.AssetToolsHelpers.get_asset_tools();assets=unreal.get_editor_subsystem(unreal.EditorAssetSubsystem);edit=unreal.MaterialEditingLibrary
unreal.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
if not os.environ.get('LAGINA_ANIMALS_ONLY'):
 for profile in json.loads((SOURCE/'profiles.json').read_text()):
  os.environ['LAGINA_HUMAN_PROFILE']=json.dumps(profile)
  runpy.run_path(str(ROOT/'Scripts/import_thaleia.py'),run_name='__main__')
 os.environ.pop('LAGINA_HUMAN_PROFILE',None)
def import_animals():
 DEST='/Game/Lagina/Population/Goat'
 options=unreal.FbxImportUI()
 for k,v in dict(import_mesh=True,import_as_skeletal=True,automated_import_should_detect_type=False,create_physics_asset=False,import_animations=False,import_materials=False,import_textures=False).items():options.set_editor_property(k,v)
 options.set_editor_property('mesh_type_to_import',unreal.FBXImportType.FBXIT_SKELETAL_MESH)
 if assets.does_asset_exist(DEST+'/SK_Goat_Skeleton'):
  options.set_editor_property('skeleton',unreal.load_asset(DEST+'/SK_Goat_Skeleton'))
 data=options.get_editor_property('skeletal_mesh_import_data');data.set_editor_property('normal_import_method',unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
 task=unreal.AssetImportTask();task.filename=str(SOURCE/'Goat.fbx');task.destination_path=DEST;task.destination_name='SK_Goat';task.automated=True;task.replace_existing=True;task.save=True;task.options=options;api.import_asset_tasks([task])
 unreal.log('GOAT IMPORTED '+str(task.imported_object_paths))
 # Import each take explicitly: reimporting a mesh does not reimport its clips.
 mesh=unreal.load_asset(DEST+'/SK_Goat')
 assert mesh and mesh.skeleton
 assert assets.save_loaded_asset(mesh.skeleton,only_if_is_dirty=False)
 for clip in ['Browse','Walk']:
  opts=unreal.FbxImportUI()
  opts.set_editor_property('automated_import_should_detect_type',False)
  opts.set_editor_property('mesh_type_to_import',unreal.FBXImportType.FBXIT_ANIMATION)
  opts.set_editor_property('import_mesh',False)
  opts.set_editor_property('import_animations',True)
  opts.set_editor_property('skeleton',mesh.skeleton)
  t=unreal.AssetImportTask();t.filename=str(SOURCE/('Goat_'+clip+'.fbx'));t.destination_path=DEST;t.destination_name='Goat_'+clip
  t.automated=True;t.replace_existing=True;t.save=True;t.options=opts
  api.import_asset_tasks([t]);unreal.log('GOAT CLIP '+clip+' '+str(t.imported_object_paths))
  a=unreal.load_asset(DEST+'/Goat_'+clip);assert a and a.get_play_length()>1,clip

 def node(mat,cls):return edit.create_material_expression(mat,cls)
 def scalar(mat,val,prop):
  n=node(mat,unreal.MaterialExpressionConstant);n.set_editor_property('r',val);edit.connect_material_property(n,'',prop)
 materials={}
 for name,color,rough in [('Coat',(.48,.40,.27),.90),('Horn',(.17,.13,.08),.65),('Hoof',(.055,.042,.03),.7),('Eye',(.20,.12,.045),.27),('Pupil',(.008,.006,.004),.22)]:
  asset='M_Goat'+name;path=DEST+'/Materials/'+asset
  m=unreal.load_asset(path) if assets.does_asset_exist(path) else api.create_asset(asset,DEST+'/Materials',unreal.Material,unreal.MaterialFactoryNew())
  edit.delete_all_material_expressions(m);m.set_editor_property('used_with_skeletal_mesh',True)
  c=node(m,unreal.MaterialExpressionVectorParameter);c.set_editor_property('parameter_name','CoatColor' if name=='Coat' else 'Color');c.set_editor_property('default_value',unreal.LinearColor(*color))
  if name=='Coat':
   p=node(m,unreal.MaterialExpressionPreSkinnedPosition);v=node(m,unreal.MaterialExpressionVertexInterpolator);edit.connect_material_expressions(p,'',v,'VS')
   n=node(m,unreal.MaterialExpressionCustom);n.set_editor_property('output_type',unreal.CustomMaterialOutputType.CMOT_FLOAT3)
   n.set_editor_property('code','float hair=.94+.06*sin(P.z*28+sin(P.x*5))*sin(P.y*31); float flank=.86+.14*sin(P.z*.09); return Coat*hair*flank;')
   pins=[]
   for pin in ['P','Coat']:
    i=unreal.CustomInput();i.set_editor_property('input_name',pin);pins.append(i)
   n.set_editor_property('inputs',pins);edit.connect_material_expressions(v,'',n,'P');edit.connect_material_expressions(c,'',n,'Coat');edit.connect_material_property(n,'',unreal.MaterialProperty.MP_BASE_COLOR)
  else:edit.connect_material_property(c,'',unreal.MaterialProperty.MP_BASE_COLOR)
  scalar(m,rough,unreal.MaterialProperty.MP_ROUGHNESS);scalar(m,.25,unreal.MaterialProperty.MP_SPECULAR);edit.recompile_material(m);materials[asset]=m
 mesh=unreal.load_asset(DEST+'/SK_Goat');slots=mesh.get_editor_property('materials')
 for i,s in enumerate(slots):s.set_editor_property('material_interface',materials[str(s.get_editor_property('imported_material_slot_name'))]);slots[i]=s
 mesh.set_editor_property('materials',slots)
 assert all(s.get_editor_property('material_interface') for s in mesh.get_editor_property('materials'))
 options=unreal.FbxImportUI();options.set_editor_property('import_as_skeletal',False);options.set_editor_property('import_materials',False);options.set_editor_property('import_textures',False);options.set_editor_property('automated_import_should_detect_type',False);options.set_editor_property('mesh_type_to_import',unreal.FBXImportType.FBXIT_STATIC_MESH)
 options.static_mesh_import_data.set_editor_property('combine_meshes',True);options.static_mesh_import_data.set_editor_property('auto_generate_collision',False)
 t=unreal.AssetImportTask();t.filename=str(SOURCE/'Amphora.fbx');t.destination_path='/Game/Lagina/Population/Props';t.destination_name='SM_Amphora';t.automated=True;t.replace_existing=True;t.save=True;t.options=options;api.import_asset_tasks([t])
 assets.save_directory('/Game/Lagina/Population',only_if_is_dirty=False,recursive=True)
 unreal.log('LAGINA POPULATION IMPORT COMPLETE')

if not os.environ.get('LAGINA_PEOPLE_ONLY'):
 import_animals()
else:
 unreal.log('LAGINA PEOPLE IMPORT COMPLETE')
