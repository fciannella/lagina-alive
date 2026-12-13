"""Adapt Copabrangorandel's CC0 goat sculpt; add a light rig, browsing/walk clips and pottery.
Original: https://opengameart.org/content/goat (2022-09-09). Source OBJ retained.
"""
import math, json
from pathlib import Path
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'ArtSource/Population';OUT.mkdir(exist_ok=True)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(OUT/'SourceAssets/goatlowrez.obj'))
goat=bpy.context.object;goat.name='Goat'
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
# Original has its feet on z=0, looking down -Y. Adult shoulder height ~80 cm.
zmin=min(v.co.z for v in goat.data.vertices);height=max(v.co.z for v in goat.data.vertices)-zmin
for v in goat.data.vertices:v.co=Vector((v.co.x*1.12/height,v.co.y*1.12/height,(v.co.z-zmin)*1.12/height))
for p in goat.data.polygons:p.use_smooth=True
print('NORMALIZED GOAT BOUNDS',[(min(v.co[i] for v in goat.data.vertices),max(v.co[i] for v in goat.data.vertices)) for i in range(3)],flush=True)
# Anatomical joints in metres, kept in source coordinates for editable animation.
bones={'root':((0,0,0),(0,0,.2),None),'body':((0,.1,.65),(0,-.25,.69),'root'),
 'neck':((0,-.23,.68),(0,-.45,.87),'body'),'head':((0,-.45,.87),(0,-.65,.82),'neck'),
 'tail':((0,.60,.65),(0,.72,.76),'body')}
for side,x in [('l',.17),('r',-.17)]:
 for end,y in [('front',-.31),('back',.40)]:
  bones[f'{end}_{side}']=((x,y,.59),(x,y,.30),'body')
  bones[f'{end}_{side}_low']=((x,y,.30),(x,y,.04),f'{end}_{side}')
bpy.ops.object.armature_add();rig=bpy.context.object;rig.name='GoatRig'
bpy.ops.object.mode_set(mode='EDIT');rig.data.edit_bones.remove(rig.data.edit_bones[0])
for name,(head,tail,parent) in bones.items():
 b=rig.data.edit_bones.new(name);b.head=head;b.tail=tail
 if parent:b.parent=rig.data.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')
for name in bones:goat.vertex_groups.new(name=name)
for v in goat.data.vertices:
 x,y,z=v.co;ww={'body':1.}
 if z<.58:
  upper=('front' if y<0 else 'back')+('_l' if x>0 else '_r')
  leg=min(1.,max(0.,(.61-z)/.14));lower=min(1.,max(0.,(.36-z)/.11))
  ww={'body':1-leg,upper:leg*(1-lower),upper+'_low':leg*lower}
 elif y<.3 and z>.62:
  head=max(min(1.,max(0.,(z-.80)/.08)),min(1.,max(0.,(-y-.40)/.12)))*min(1.,max(0.,(z-.65)/.12))
  neck=min(1.,max(0.,(-y-.08)/.18))*min(1.,max(0.,(z-.58)/.20))*(1-head)
  ww={'body':1-head-neck,'neck':neck,'head':head}
 elif y>.56 and z>.61:ww={'tail':min(1.,(y-.56)/.10),'body':1-min(1.,(y-.56)/.10)}
 for name,w in ww.items():
  if w>0:goat.vertex_groups[name].add([v.index],w,'REPLACE')
goat.parent=rig;mod=goat.modifiers.new('Skin','ARMATURE');mod.object=rig
# Separate small eyes make the natural horizontal pupil readable at close range.
def mat(name,color,rough=.8):
 m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
 n=m.node_tree.nodes.get('Principled BSDF');n.inputs['Base Color'].default_value=(*color,1);n.inputs['Roughness'].default_value=rough;return m
fur=mat('M_GoatCoat',(.47,.40,.29));horn=mat('M_GoatHorn',(.17,.13,.08));hoof=mat('M_GoatHoof',(.055,.042,.03));eye=mat('M_GoatEye',(.20,.12,.045),.28);pupil=mat('M_GoatPupil',(.008,.006,.004),.22)
goat.data.materials.clear()
for m in [fur,horn,hoof]:goat.data.materials.append(m)
for p in goat.data.polygons:
 c=sum((goat.data.vertices[i].co for i in p.vertices),Vector())/len(p.vertices)
 p.material_index=1 if c.z>1.06 else 2 if c.z<.085 else 0
meshes=[goat]
for side in [-1,1]:
 for name,loc,scale,material in [('Eye',(.104*side,-.438,.967),(.012,.020,.016),eye),('Pupil',(.115*side,-.438,.967),(.004,.014,.005),pupil)]:
  bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=1,location=loc)
  o=bpy.context.object;o.name=name;o.scale=scale;bpy.ops.object.transform_apply(location=True,rotation=True,scale=True);o.data.materials.append(material)
  for p in o.data.polygons:p.use_smooth=True
  o.vertex_groups.new(name='head').add(list(range(len(o.data.vertices))),1,'REPLACE');o.parent=rig;mo=o.modifiers.new('Skin','ARMATURE');mo.object=rig;meshes.append(o)
scene=bpy.context.scene;scene.render.fps=24
for clip,frames in [('Browse',144),('Walk',32)]:
 rig.animation_data_create();action=bpy.data.actions.new(clip);rig.animation_data.action=action
 for f in range(1,frames+2):
  t=(f-1)/frames*2*math.pi
  for b in rig.pose.bones:b.rotation_mode='XYZ';b.rotation_euler=(0,0,0)
  # Rotations are in each bone's local frame. X is the transverse pitch axis.
  if clip=='Browse':
   rig.pose.bones['neck'].rotation_euler.x=.48*(.5-.5*math.cos(t))
   rig.pose.bones['head'].rotation_euler.x=.25*(.5-.5*math.cos(t))+.025*math.sin(t*7)
   rig.pose.bones['head'].rotation_euler.y=.06*math.sin(t)
  else:
   for side,phase in [('l',0),('r',math.pi)]:
    for end,offset in [('front',0),('back',math.pi)]:
     s=math.sin(t+phase+offset)
     rig.pose.bones[f'{end}_{side}'].rotation_euler.x=.30*s
     rig.pose.bones[f'{end}_{side}_low'].rotation_euler.x=.25*max(0,-s)
   rig.pose.bones['head'].rotation_euler.x=.035*math.sin(2*t)
  rig.pose.bones['tail'].rotation_euler.z=.13*math.sin(t*3)
  for b in rig.pose.bones:b.keyframe_insert('rotation_euler',frame=f,group=b.name)
 action.use_fake_user=True
scene.frame_start=1;scene.frame_end=145;rig.animation_data.action=bpy.data.actions['Browse'];scene.frame_set(1)
bpy.ops.object.select_all(action='DESELECT');rig.select_set(True)
for o in meshes:o.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'Goat.blend'))
bpy.ops.export_scene.fbx(filepath=str(OUT/'Goat.fbx'),use_selection=True,add_leaf_bones=False,bake_anim=True,bake_anim_use_all_actions=True,bake_anim_use_nla_strips=False,bake_anim_simplify_factor=0,axis_forward='-Z',axis_up='Y')
# Separate takes make animation reimports deterministic in Unreal.
for clip,frames in [('Browse',144),('Walk',32)]:
 rig.animation_data.action=bpy.data.actions[clip];scene.frame_start=1;scene.frame_end=frames+1;scene.frame_set(1)
 bpy.ops.export_scene.fbx(filepath=str(OUT/('Goat_'+clip+'.fbx')),use_selection=True,add_leaf_bones=False,bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_simplify_factor=0,axis_forward='-Z',axis_up='Y')
rig.animation_data.action=bpy.data.actions['Browse'];scene.frame_end=145
# Preview geometry and rig at rest before importing.
scene.frame_set(1)
for loc,power,size in [((2,-3,4),500,3),((-2,-1,2),150,2)]:
 bpy.ops.object.light_add(type='AREA',location=loc);l=bpy.context.object;l.data.energy=power;l.data.size=size;l.rotation_euler=(Vector((0,0,.55))-l.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(2,-3,1.6));c=bpy.context.object;c.rotation_euler=(Vector((0,0,.55))-c.location).to_track_quat('-Z','Y').to_euler();c.data.type='ORTHO';c.data.ortho_scale=1.8
scene.camera=c;scene.render.engine='CYCLES';scene.cycles.samples=20;scene.render.resolution_x=850;scene.render.resolution_y=650;scene.render.resolution_percentage=100;scene.render.filepath=str(OUT/'Goat-preview.png');bpy.ops.render.render(write_still=True)
# Open amphora, handles, foot and incised rim; a modest daily-life prop.
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
verts=[];faces=[]
profile=[(.10,0),(.12,.025),(.09,.05),(.15,.13),(.22,.25),(.23,.36),(.20,.47),(.12,.54),(.095,.60),(.095,.65),(.115,.66),(.115,.68),(.075,.68),(.075,.60),(.10,.54),(.18,.47),(.205,.36),(.195,.25),(.13,.14),(.07,.10)]
for r,z in profile:
 for i in range(48):verts.append((r*math.cos(i*math.tau/48),r*math.sin(i*math.tau/48),z))
for j in range(len(profile)-1):
 for i in range(48):a=j*48+i;b=j*48+(i+1)%48;faces.append((a,b,b+48,a+48))
mesh=bpy.data.meshes.new('Amphora');mesh.from_pydata(verts,[],faces);o=bpy.data.objects.new('Amphora',mesh);bpy.context.collection.objects.link(o)
parts=[o]
for side in [-1,1]:
 curve=bpy.data.curves.new('Handle','CURVE');curve.dimensions='3D';curve.bevel_depth=.023;curve.bevel_resolution=3
 spl=curve.splines.new('BEZIER');spl.bezier_points.add(3)
 for b,co in zip(spl.bezier_points,[(side*.095,0,.62),(side*.23,0,.61),(side*.30,0,.48),(side*.19,0,.42)]):b.co=co;b.handle_left_type='AUTO';b.handle_right_type='AUTO'
 h=bpy.data.objects.new('Handle',curve);bpy.context.collection.objects.link(h);parts.append(h)
bpy.ops.object.select_all(action='DESELECT')
for p in parts:p.select_set(True)
bpy.context.view_layer.objects.active=o;bpy.ops.object.convert(target='MESH');bpy.ops.object.join()
for p in o.data.polygons:p.use_smooth=True
bpy.ops.export_scene.fbx(filepath=str(OUT/'Amphora.fbx'),use_selection=True,bake_anim=False,axis_forward='-Z',axis_up='Y')
print('POPULATION ANIMALS AND PROPS BUILT',flush=True)
