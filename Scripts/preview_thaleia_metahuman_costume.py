"""Check the new costume against retargeted Unreal poses, preserving FBX units."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector

root=Path(__file__).resolve().parents[1]/'ArtSource/ThaleiaMetaHuman'
bpy.ops.wm.open_mainfile(filepath=str(root/('ThaleiaCostume-Motion.blend' if '--motion' in sys.argv else 'ThaleiaCostume.blend')))
scene=bpy.context.scene
rig=next(o for o in scene.objects if o.type=='ARMATURE')
body=bpy.data.objects['Thaleia_Body.001']
for mod in list(body.modifiers):body.modifiers.remove(mod)
mod=body.modifiers.new('Pose preview','ARMATURE');mod.object=rig
rig.animation_data_clear()
out=root/('MotionPreview' if '--motion' in sys.argv else 'FitPreview');out.mkdir(exist_ok=True)
for clip,file in [('Idle','Idle'),('Walk','Walk')]:
    before=set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(root/'Poses'/(file+'.fbx')),automatic_bone_orientation=False)
    imported=set(bpy.data.objects)-before
    source=next(o for o in imported if o.type=='ARMATURE')
    for o in imported:o.hide_render=True
    low,high=source.animation_data.action.frame_range
    for label,fraction in ([('standing',.3),('back',.3)] if clip=='Idle' else [('stride',.25),('step',.75)]):
        scene.frame_set(int(low+(high-low)*fraction));bpy.context.view_layer.update()
        # UE's export animates a centimetre FBX root. Copy world poses instead
        # of attaching that object's scale channels to our metre-scale rig.
        for bone in sorted(rig.pose.bones,key=lambda b:len(b.parent_recursive)):
            if bone.name in source.pose.bones:
                bone.matrix=rig.matrix_world.inverted()@source.matrix_world@source.pose.bones[bone.name].matrix
                bpy.context.view_layer.update()
        bpy.context.view_layer.update()
        center=(rig.matrix_world@rig.pose.bones['pelvis'].matrix).translation
        cam=scene.camera
        cam.location=Vector((-1.8,3.4,1.65) if label=='back' else (1.8,-3.4,1.65))+Vector((center.x,center.y,0))
        cam.rotation_euler=(Vector((center.x,center.y,.8))-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.ortho_scale=1.7
        scene.render.filepath=str(out/(label+'.png'));bpy.ops.render.render(write_still=True)
    for o in imported:bpy.data.objects.remove(o,do_unlink=True)
