"""Render actual model geometry for visual review; run with Blender in background."""
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'ArtSource/Lagina/LaginaArchitecture.blend'))
for obj in bpy.data.objects:
    obj.hide_render = True

# Two historical compositions per row; plain background is the new marble mesh.
names = ['SM_Frieze_West_03','SM_Frieze_West_04','SM_Frieze_North_03',
         'SM_Frieze_East_03','SM_Frieze_South_02','SM_Frieze_Altar_01']
for i,name in enumerate(names):
    obj=bpy.data.objects[name];obj.hide_render=False
    obj.location=((-1.65 if i%2==0 else 1.65), 1.5-(i//2)*1.5,0)
scene=bpy.context.scene
scene.render.engine='CYCLES';scene.cycles.samples=40;scene.cycles.use_denoising=True
scene.render.resolution_x=2200;scene.render.resolution_y=1550;scene.render.resolution_percentage=100
scene.world.color=(.04,.04,.04)
for location,power,size in [((-5,4,2.2),550,1.5),((3,-2,5),45,4)]:
    data=bpy.data.lights.new('Studio softbox','AREA');data.energy=power;data.size=size
    obj=bpy.data.objects.new(data.name,data);bpy.context.collection.objects.link(obj);obj.location=location
    obj.rotation_euler=(-obj.location).to_track_quat('-Z','Y').to_euler()
data=bpy.data.cameras.new('Relief study');obj=bpy.data.objects.new(data.name,data)
bpy.context.collection.objects.link(obj);obj.location=(0,-.1,10)
obj.rotation_euler=(-obj.location).to_track_quat('-Z','Y').to_euler();data.type='ORTHO';data.ortho_scale=7.3
scene.camera=obj
scene.render.filepath=str(ROOT/'docs/lagina/frieze-studies.png')
bpy.ops.render.render(write_still=True)
