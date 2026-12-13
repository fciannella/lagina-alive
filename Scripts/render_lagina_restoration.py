"""Render the actual new relief geometry, without photographic textures."""
from pathlib import Path
import json
import math
import sys
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'ArtSource/Lagina/LaginaArchitecture.blend'))
for obj in bpy.data.objects:
    obj.hide_render=True
names=['SM_FriezeRestored_West_03','SM_FriezeRestored_West_04',
       'SM_FriezeRestored_North_04','SM_FriezeRestored_East_03',
       'SM_FriezeRestored_South_03','SM_FriezeRestored_South_07']
all_panels='--all' in sys.argv
if all_panels:
    names=[p['asset'] for p in json.loads((ROOT/'Config/LaginaFriezeRestoration.json').read_text())['panels']]
columns=3 if all_panels else 2
rows=math.ceil(len(names)/columns)
for i,name in enumerate(names):
    obj=bpy.data.objects[name];obj.hide_render=False
    obj.location=((i%columns-(columns-1)/2)*5.6,((rows-1)/2-i//columns)*1.8,0)
scene=bpy.context.scene
scene.render.engine='CYCLES';scene.cycles.samples=32;scene.cycles.use_denoising=True
scene.render.resolution_x=2800;scene.render.resolution_y=1600;scene.render.resolution_percentage=100
if all_panels:
    scene.render.resolution_x=3600;scene.render.resolution_y=3400
scene.world.color=(.04,.04,.04)
for location,power,size in [((-5,5,3),800,2),((4,-2,6),90,5)]:
    data=bpy.data.lights.new('Restoration softbox','AREA');data.energy=power;data.size=size
    obj=bpy.data.objects.new(data.name,data);bpy.context.collection.objects.link(obj);obj.location=location
    obj.rotation_euler=(-obj.location).to_track_quat('-Z','Y').to_euler()
if all_panels:
    # Distant lighting avoids one row casting a large shadow across another.
    for light in bpy.data.objects:
        if light.type=='LIGHT': light.hide_render=True
    data=bpy.data.lights.new('Even gallery raking light','SUN');data.energy=2;data.angle=.18
    obj=bpy.data.objects.new(data.name,data);bpy.context.collection.objects.link(obj)
    obj.rotation_euler=Vector((10,-15,-12)).to_track_quat('-Z','Y').to_euler()
    data=bpy.data.lights.new('Gallery fill','AREA');data.energy=1800;data.size=20
    obj=bpy.data.objects.new(data.name,data);bpy.context.collection.objects.link(obj);obj.location=(5,-5,20)
    obj.rotation_euler=(-obj.location).to_track_quat('-Z','Y').to_euler()
data=bpy.data.cameras.new('Restoration study');obj=bpy.data.objects.new(data.name,data)
bpy.context.collection.objects.link(obj);obj.location=(0,-.1,12)
obj.rotation_euler=(-obj.location).to_track_quat('-Z','Y').to_euler();data.type='ORTHO';data.ortho_scale=11.4
if all_panels: data.ortho_scale=17.4
scene.camera=obj
scene.render.filepath=str(ROOT/'docs/lagina/frieze-restoration-meshes.png')
if all_panels: scene.render.filepath=str(ROOT/'docs/lagina/frieze-restoration-all.png')
bpy.ops.render.render(write_still=True)
