"""Build Thaleia's first human mesh on the shipped mannequin animation skeleton.

Blender --background --python Scripts/build_thaleia.py
Requires MPFB 2 source and the CC0 asset packs; paths can be set with
THALEIA_MPFB and THALEIA_ASSETS. See ArtSource/Population/Costume-references.txt.
"""
import os, sys, json, math, shutil
from pathlib import Path
import bpy, addon_utils
from mathutils import Vector, Matrix

ROOT=Path(__file__).resolve().parents[1]
PROFILE=json.loads(os.environ.get('LAGINA_HUMAN_PROFILE','{}'))
NAME=PROFILE.get('name','Thaleia')
COSTUME=dict(PROFILE) if PROFILE else dict(name='Thaleia',gender=0,garment='long_chiton',himation=True)
COSTUME.setdefault('garment','long_chiton')
OUT=ROOT/'ArtSource'/('Population/'+NAME if PROFILE else 'Thaleia'); OUT.mkdir(parents=True,exist_ok=True)
ASSETS=Path(os.environ.get('THALEIA_ASSETS',str(OUT/'SourceAssets')))
sys.path.insert(0,os.environ.get('THALEIA_MPFB','/tmp/lagina-mpfb2')+'/src')
bpy.utils.extension_path_user=lambda package,path='',create=False:'/tmp/lagina-mpfb-user/'+path
addon_utils.enable('mpfb',default_set=True)
from mpfb.services.humanservice import HumanService
from mpfb.services.targetservice import TargetService
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
info=TargetService.get_default_macro_info_dict()
info.update(gender=PROFILE.get('gender',0.),age=PROFILE.get('age',.5),muscle=PROFILE.get('muscle',.4),weight=PROFILE.get('weight',.45))
body=HumanService.create_human(macro_detail_dict=info)
skin=PROFILE.get('skin','young_caucasian_female');hair=PROFILE.get('hair','ponytail01')
HumanService.set_character_skin(str(ASSETS/f'skins/{skin}/{skin}.mhmat'),body,skin_type='GAMEENGINE')
HumanService.add_builtin_rig(body,'game_engine')
source=next(o for o in bpy.data.objects if o.type=='ARMATURE')
assets=[('eyes/low-poly/low-poly.mhclo','Eyes'),('eyebrows/eyebrow001/eyebrow001.mhclo','Eyebrows'),
        ('teeth/teeth_base/teeth_base.mhclo','Teeth'),(f'hair/{hair}/{hair}.mhclo','Hair')]
for path,kind in assets:
    if PROFILE and kind=='Teeth': continue
    HumanService.add_mhclo_asset(str(ASSETS/path),body,asset_type=kind,material_type='GAMEENGINE',subdiv_levels=1)
# A few expressive shapes, driven gently at runtime. No phoneme-accurate claim.
facekeys=['eyeBlinkLeft','eyeBlinkRight','jawOpen','mouthSmileLeft','mouthSmileRight']
for name in facekeys:
    TargetService.load_target(body,str(ASSETS/'targets/faceunits'/f'{name}.target'),name=name,weight=0)
objects=[o for o in bpy.data.objects if o.type=='MESH']
for obj in objects:
    for mod in obj.modifiers:
        if mod.type=='ARMATURE': mod.show_viewport=False;mod.show_render=False
bpy.context.view_layer.update()
# Bake masks/helpers and macro shape into a compact mesh, preserving UVs,
# weights and facial deltas through the same evaluated vertex topology.
meshes=[]
for obj in objects:
    dg=bpy.context.evaluated_depsgraph_get()
    mesh=bpy.data.meshes.new_from_object(obj.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
    copy=bpy.data.objects.new(obj.name.replace('Human',NAME),mesh);bpy.context.collection.objects.link(copy)
    for group in obj.vertex_groups: copy.vertex_groups.new(name=group.name)
    copy.shape_key_add(name='Basis')
    if obj==body:
        for name in facekeys:
            key=body.data.shape_keys.key_blocks[name];key.value=1;bpy.context.view_layer.update()
            dg=bpy.context.evaluated_depsgraph_get(); shaped=obj.evaluated_get(dg).to_mesh()
            assert len(shaped.vertices)==len(mesh.vertices)
            dest=copy.shape_key_add(name=name);dest.value=0
            for a,b in zip(dest.data,shaped.vertices): a.co=b.co
            obj.evaluated_get(dg).to_mesh_clear();key.value=0;bpy.context.view_layer.update()
    for p in mesh.polygons: p.use_smooth=True
    meshes.append(copy)
for obj in objects: bpy.data.objects.remove(obj,do_unlink=True)
# Keep the reference bone matrices intact so existing locomotion/RoomRig work.
bpy.ops.import_scene.fbx(filepath=str(ROOT/'ArtSource/Thaleia/QuinnReference.fbx'),automatic_bone_orientation=False)
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE' and o!=source)
bpy.context.view_layer.update()
rig_world=rig.matrix_world.copy();rig.parent=None;rig.matrix_world=rig_world
for obj in list(bpy.data.objects):
    if 'Quinn' in obj.name and obj.type=='MESH': bpy.data.objects.remove(obj,do_unlink=True)
bpy.context.view_layer.update()
# Bone-head landmarks, not FBX display tails (which are not anatomical axes).
mapname={'Root':'root','spine_02':'spine_03','spine_03':'spine_05'}
anchors={'spine_02':'spine_03','spine_03':'spine_04'}
sourceheads={b.name:source.matrix_world@b.head_local for b in source.data.bones}
targetheads={b.name:rig.matrix_world@b.head_local for b in rig.data.bones}
targetheads['Root']=Vector((0,0,.004));targetheads['root']=Vector((0,0,0))
transforms={}
for bone in source.data.bones:
    name=bone.name; a=sourceheads[name]; b=targetheads.get(anchors.get(name,name),targetheads['root'])
    child=None
    if name=='pelvis': child='spine_01'
    elif name=='spine_03': child='neck_01'
    elif name=='hand_l': child='middle_01_l'
    elif name=='hand_r': child='middle_01_r'
    elif bone.children: child=bone.children[0].name
    scale=1.1
    if child:
        u=sourceheads[child]-a;v=targetheads.get(anchors.get(child,child),targetheads['root'])-b
        rotation=u.rotation_difference(v).to_matrix();length=v.length/u.length
        axis=u.normalized();stretch=Matrix.Identity(3)+(length/scale-1)*Matrix([[axis[i]*axis[j] for j in range(3)] for i in range(3)])
        linear=rotation@stretch*scale
    else:
        # Terminal fingers follow their parent axis; face keeps natural proportions.
        parent=bone.parent
        if name=='head': linear=Matrix.Scale(1.12,3)
        elif parent:
            u=a-sourceheads[parent.name];v=b-targetheads.get(anchors.get(parent.name,parent.name),targetheads['root'])
            linear=u.rotation_difference(v).to_matrix()*min(1.5,max(.8,v.length/u.length))
        else: linear=Matrix.Scale(1.15,3)
    transforms[name]=(a,b,linear)
for obj in meshes:
    groups={g.index:g.name for g in obj.vertex_groups}
    weights=[]
    for vert in obj.data.vertices:
        ww=[(groups[g.group],g.weight) for g in vert.groups if groups[g.group] in transforms and g.weight>.0001]
        total=sum(w for _,w in ww)
        weights.append([(n,w/total) for n,w in ww] if total else [('head',1.)])
    for key in obj.data.shape_keys.key_blocks:
        for vert,ww in zip(key.data,weights):
            co=vert.co.copy();vert.co=sum((w*(transforms[n][1]+transforms[n][2]@(co-transforms[n][0])) for n,w in ww),Vector())
    for v,k in zip(obj.data.vertices,obj.data.shape_keys.key_blocks[0].data):v.co=k.co
    obj.vertex_groups.clear()
    for bone in rig.data.bones:obj.vertex_groups.new(name=bone.name)
    obj.vertex_groups.new(name='root')
    for i,ww in enumerate(weights):
        for n,w in ww: obj.vertex_groups[mapname.get(n,n)].add([i],w,'ADD')
    obj.parent=rig;obj.matrix_parent_inverse=rig.matrix_world.inverted()
    modifier=obj.modifiers.new('Animation','ARMATURE');modifier.object=rig
bpy.data.objects.remove(source,do_unlink=True)
# Linen and teal hem: fictional guide clothing, not a claimed ancient costume.
def material(name,color,roughness=.8,metallic=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    n=m.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(*color,1)
    n.inputs['Roughness'].default_value=roughness;n.inputs['Metallic'].default_value=metallic
    m.diffuse_color=(*color,1);return m
if os.environ.get('LAGINA_BODY_ONLY'):
    bpy.ops.wm.save_as_mainfile(filepath='/tmp/lagina-cloth-body.blend')
    for z in [.95,1.05,1.15,1.25,1.35,1.43,1.48]:
        vs=[v.co for v in next(o for o in meshes if o.name==NAME).data.vertices if abs(v.co.z-z)<.025 and abs(v.co.x)<.23]
        print('BODYSECTION',z,[(round(min(v[i] for v in vs),3),round(max(v[i] for v in vs),3)) for i in range(3)])
    raise SystemExit(0)
sys.path.insert(0,str(ROOT/'Scripts'))
from lagina_clothing import add_clothing
add_clothing(meshes,rig,COSTUME,material)
# Give imported assets stable material names and collect their texture files.
texture_dir=OUT/'Textures';texture_dir.mkdir(exist_ok=True)
manifest=[]
for obj in meshes:
    for mat in obj.data.materials:
        if not mat:continue
        if not mat.name.startswith('M_Thaleia'):mat.name='M_Thaleia_'+obj.name.replace(NAME+'.','')
        textures=[]
        for node in mat.node_tree.nodes:
            if node.type=='TEX_IMAGE' and node.image:
                path=Path(bpy.path.abspath(node.image.filepath));dest=texture_dir/path.name
                if path.exists() and path.resolve()!=dest.resolve():shutil.copy2(path,dest)
                node.image.filepath=str(dest);textures.append(dest.name)
        manifest.append(dict(material=mat.name,textures=textures,object=obj.name,color=list(mat.diffuse_color[:3])))
(OUT/'materials.json').write_text(json.dumps(manifest,indent=2))
# Preserve the build scene, then export the selected skeleton and human geometry.
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True)
for o in meshes:o.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(NAME+'.blend')))
bpy.ops.export_scene.fbx(filepath=str(OUT/(NAME+'.fbx')),use_selection=True,add_leaf_bones=False,bake_anim=False,
    use_mesh_modifiers=False,axis_forward='-Z',axis_up='Y',path_mode='COPY',embed_textures=False)
print('THALEIA BUILT',[(o.name,len(o.data.vertices)) for o in meshes],flush=True)
# Portrait preview of the exact exported geometry.
for obj in list(bpy.data.objects):
    if obj.type=='EMPTY':bpy.data.objects.remove(obj,do_unlink=True)
world=bpy.context.scene.world or bpy.data.worlds.new('Studio');bpy.context.scene.world=world
world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.18,.22,.25,1);world.node_tree.nodes['Background'].inputs[1].default_value=.45
for loc,power,size in [((2,-3,4),450,4),((-2,-1,2),200,3),((0,2,3),350,2)]:
    bpy.ops.object.light_add(type='AREA',location=loc);light=bpy.context.object;light.data.energy=power;light.data.shape='DISK';light.data.size=size
    light.rotation_euler=(Vector((0,0,1.2))-light.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(.30,-3.1,1.6));cam=bpy.context.object
cam.rotation_euler=(Vector((0,0,.95))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=2.05
scene=bpy.context.scene;scene.camera=cam;scene.render.engine='CYCLES';scene.cycles.samples=24
scene.render.resolution_x=700;scene.render.resolution_y=900;scene.render.resolution_percentage=100
scene.render.filepath=str(OUT/'Thaleia-preview.png');bpy.ops.render.render(write_still=True)
