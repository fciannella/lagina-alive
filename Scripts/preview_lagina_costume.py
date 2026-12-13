"""Render costume fit using the same exported Unreal idle/walk clips as the world.
Set LAGINA_COSTUME_BLEND and optionally LAGINA_POSE_DIR to exported FBXs.
"""
import bpy,os,sys
from pathlib import Path
from mathutils import Vector
path=Path(os.environ['LAGINA_COSTUME_BLEND'])
bpy.ops.wm.open_mainfile(filepath=str(path))
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
original=set(bpy.data.objects)
out=path.parent/'FitPreview';out.mkdir(exist_ok=True)
world=bpy.context.scene.world or bpy.data.worlds.new('Studio');bpy.context.scene.world=world
world.use_nodes=True;world.node_tree.nodes['Background'].inputs[0].default_value=(.16,.19,.22,1);world.node_tree.nodes['Background'].inputs[1].default_value=.5
for loc,power,size in [((2,-3,4),450,4),((-2,-1,2),200,3),((0,2,3),350,2)]:
    bpy.ops.object.light_add(type='AREA',location=loc);light=bpy.context.object;light.data.energy=power;light.data.shape='DISK';light.data.size=size
    light.rotation_euler=(Vector((0,0,1.2))-light.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(1.8,-3.4,1.65));cam=bpy.context.object
cam.rotation_euler=(Vector((0,0,.95))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=2.0
scene=bpy.context.scene;scene.camera=cam;scene.render.engine='CYCLES';scene.cycles.samples=24
scene.render.resolution_x=650;scene.render.resolution_y=850;scene.render.resolution_percentage=100
for clip in ['Idle','Walk']:
    before=set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(Path(os.environ.get('LAGINA_POSE_DIR','/tmp/lagina-cloth-poses'))/(clip+'.fbx')),automatic_bone_orientation=False)
    imported=set(bpy.data.objects)-before
    source=next(o for o in imported if o.type=='ARMATURE')
    print('POSE',clip,'rig transforms',tuple(rig.scale),tuple(source.scale),'range',source.animation_data.action.frame_range[:],flush=True)
    rig.animation_data_create();rig.animation_data.action=source.animation_data.action;rig.animation_data.action_slot=source.animation_data.action_slot
    low,high=source.animation_data.action.frame_range
    for o in imported:bpy.data.objects.remove(o,do_unlink=True)
    for label,fraction in ([('standing',.3),('back',.3)] if clip=='Idle' else [('stride',.25),('step',.75)]):
        scene.frame_set(int(low+(high-low)*fraction));bpy.context.view_layer.update()
        center=(rig.matrix_world @ rig.pose.bones['pelvis'].matrix).translation
        cam.location=Vector((-1.8,3.4,1.65) if label=='back' else (1.8,-3.4,1.65))+Vector((center.x,center.y,0))
        cam.rotation_euler=(Vector((center.x,center.y,.95))-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(out/(label+'.png'));bpy.ops.render.render(write_still=True)
