"""Render actual ornament meshes for review, without photographic textures.

Blender --background --python Scripts/render_lagina_sculpture.py --
  [--blend path/to/baseline.blend] [--prefix /tmp/before]
"""
import argparse
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser()
p.add_argument('--blend',default=str(ROOT/'ArtSource/Lagina/LaginaArchitecture.blend'))
p.add_argument('--prefix',default=str(ROOT/'docs/lagina/sculpture-refined'))
args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=args.blend)
for o in bpy.data.objects:o.hide_render=True
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=32
scene.cycles.use_denoising=True
scene.render.resolution_x=1200;scene.render.resolution_y=1200;scene.render.resolution_percentage=100
scene.world.color=(.12,.12,.12)
lights=[]
for pos,energy,size in [((-3,-4,5),550,3),((4,-1,2),100,3),((1,3,4),180,2)]:
    data=bpy.data.lights.new('Sculpture softbox','AREA');data.energy=energy;data.size=size
    o=bpy.data.objects.new(data.name,data);bpy.context.collection.objects.link(o)
    o.location=pos;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler();lights.append(o)
data=bpy.data.cameras.new('Carving review');cam=bpy.data.objects.new(data.name,data)
bpy.context.collection.objects.link(cam);scene.camera=cam;data.type='ORTHO'
for name,label in [('SM_Corinthian','capital'),('SM_LionSpout','lion')]:
    o=bpy.data.objects[name];o.hide_render=False
    if label=='capital':
        o.location=(0,0,-7.30);data.ortho_scale=1.95
        target=Vector((0,0,.55));cam.location=(2.7,-4,1.5)
    else:
        o.scale=(4,4,4);o.rotation_euler=(math.pi/2,0,0);data.ortho_scale=1.95
        target=Vector((0,0,0));cam.location=(.25,-4,.2)
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=args.prefix+'-'+label+'.png';bpy.ops.render.render(write_still=True)
    o.hide_render=True
