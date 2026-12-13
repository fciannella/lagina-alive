"""Offline linen draping on Thaleia's exported MetaHuman body (Blender).

This is a tailoring work file. It does not overwrite the playable costume.
The initial sewn shell has excess fabric; the animated waist constraint gathers
it while gravity and body/self collisions settle the folds. Review the result
before skinning it. Dimensions are metres, derived from the exported body.
"""
from pathlib import Path
import math
import json
import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'ArtSource/ThaleiaMetaHuman'
bpy.ops.wm.open_mainfile(filepath=str(OUT / 'ThaleiaBody.blend'))
scene = bpy.context.scene
body = next(o for o in scene.objects if o.type == 'MESH')
rig = next(o for o in scene.objects if o.type == 'ARMATURE')
# Apply the FBX centimetre parent transform without modifying the skeleton.
world = body.matrix_world.copy()
body.parent = None
body.matrix_world = Matrix.Identity(4)
body.data.transform(world)
for mod in list(body.modifiers):
    body.modifiers.remove(mod)
body.data.update()
surface = BVHTree.FromPolygons([v.co for v in body.data.vertices],
                               [tuple(p.vertices) for p in body.data.polygons])
torso_faces = [tuple(p.vertices) for p in body.data.polygons
               if abs(p.center.x) < .195 or p.center.z > 1.30]
torso = BVHTree.FromPolygons([v.co for v in body.data.vertices], torso_faces)
body.modifiers.new('Tailoring collision body', 'COLLISION')
body.collision.thickness_outer = .004
body.collision.thickness_inner = .002
body.collision.cloth_friction = 8

def material(name, color, roughness):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = roughness
    return m

body.data.materials.clear()
body.data.materials.append(material('Tailoring form', (.26, .20, .16), .7))
linen = material('Ivory linen', (.80, .76, .64), .84)
bsdf = linen.node_tree.nodes.get('Principled BSDF')
bsdf.inputs['Sheen Weight'].default_value = .25
noise = linen.node_tree.nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 1200
bump = linen.node_tree.nodes.new('ShaderNodeBump')
bump.inputs['Distance'].default_value = .00015
bump.inputs['Strength'].default_value = .22
linen.node_tree.links.new(noise.outputs['Fac'], bump.inputs['Height'])
linen.node_tree.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

# Cloth rings follow the broad cut of the garment, not the skin contour.
shape = [(.10,.32,.21,-.025),(.60,.30,.20,-.025),(.89,.265,.20,-.025),
         (1.00,.265,.20,-.025),(1.12,.245,.18,-.035),
         (1.23,.225,.16,-.02),(1.365,.195,.10,.012)]
def section(z):
    for a,b in zip(shape,shape[1:]):
        if z <= b[0]:
            t=max(0,min(1,(z-a[0])/(b[0]-a[0])))
            return tuple(a[i]+(b[i]-a[i])*t for i in (1,2,3))
    return shape[-1][1:]

def outside_body(co, clearance=.012):
    x,y,z=co
    center=Vector((0,-.015,z))
    direction=Vector((x,y+.015,0)).normalized()
    hit,_,_,_=torso.ray_cast(center+direction*.8,-direction,.8)
    if hit is not None and (co-center).length < (hit-center).length+clearance:
        co = hit+direction*clearance
    return co

verts=[]; faces=[]; uv=[]
half=48; rows=85
for side in (0,1):
    start=len(verts)
    for j in range(rows):
        t=j/(rows-1)
        for i in range(half+1):
            base=math.pi*i/half
            # Armholes open above the axilla and close again at the shoulder.
            z=.10+(1.365-.10)*t
            opening=.32*math.sin(math.pi*max(0,min(1,(z-1.19)/.175))) if z>1.19 else 0
            a=opening+(math.pi-2*opening)*i/half
            if side:a=-a
            rx,ry,cy=section(z)
            fold=.014*math.sin(21*a+.18*math.sin(z*4))*(1-.65*t)
            co=Vector(((rx+fold)*math.cos(a),cy+(ry+fold)*math.sin(a),z))
            if z>1.02:co=outside_body(co)
            verts.append(co);uv.append((i/half*.5+side*.5,t*.9))
            if j and i:
                n=start+j*(half+1)+i
                f=(n-half-2,n-half-1,n,n-1)
                faces.append(f if not side else tuple(reversed(f)))
    previous=start+(rows-1)*(half+1)
    outer=previous
    for j in range(1,9):
        t=j/8
        current=len(verts)
        for i in range(half+1):
            a=math.pi*i/half*(-1 if side else 1)
            inner=Vector((.074*math.cos(a),.008+.070*math.sin(a),1.385-.055*max(0,-math.sin(a))**3))
            co=verts[outer+i].lerp(inner,t)
            co.z += .018*math.sin(math.pi*t)*abs(math.cos(a))
            if abs(co.x)>.085:
                hit,_,_,_=surface.ray_cast(Vector((co.x,co.y,1.52)),Vector((0,0,-1)),.22)
                if hit is not None:co.z=max(co.z,hit.z+.009)
            verts.append(co);uv.append((i/half*.5+side*.5,.9+.1*t))
            if i:
                f=(previous+i-1,previous+i,current+i,current+i-1)
                faces.append(f if not side else tuple(reversed(f)))
        previous=current

mesh=bpy.data.meshes.new('Sewn linen panels')
mesh.from_pydata(verts,[],faces);mesh.update()
obj=bpy.data.objects.new('Thaleia_Chiton_Drape',mesh)
bpy.context.collection.objects.link(obj)
layer=mesh.uv_layers.new(name='GarmentUV')
for poly in mesh.polygons:
    for index in poly.loop_indices:
        layer.data[index].uv=uv[mesh.loops[index].vertex_index]
bm=bmesh.new();bm.from_mesh(mesh)
bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00005)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bm.to_mesh(mesh);bm.free()
mesh.materials.append(linen)
for poly in mesh.polygons:poly.use_smooth=True

pins=obj.vertex_groups.new(name='Shoulders and girdle')
obj.shape_key_add(name='Basis')
gather=obj.shape_key_add(name='Gather waist')
waist_count=0
for vertex in mesh.vertices:
    x,y,z=vertex.co
    # A narrow fixed belt holds the waist; excess cloth gathers below it.
    if abs(z-1.00)<.009:
        pins.add([vertex.index],1,'REPLACE');waist_count+=1
        center=Vector((0,-.025,z));direction=(vertex.co-center).normalized()
        hit,_,_,_=torso.ray_cast(center+direction*.6,-direction,.6)
        if hit is not None:gather.data[vertex.index].co=hit+direction*.014
    elif z>1.355 and .100<abs(x)<.173 and abs(y-.01)<.045:
        pins.add([vertex.index],1,'REPLACE')
assert waist_count>50, 'Waist ring must be present before simulation.'
gather.value=0;gather.keyframe_insert('value',frame=1)
gather.value=1;gather.keyframe_insert('value',frame=24)
cloth=obj.modifiers.new('Gravity drape', 'CLOTH')
settings=cloth.settings
settings.quality=8
settings.mass=.22
settings.tension_stiffness=25
settings.compression_stiffness=25
settings.shear_stiffness=10
settings.bending_stiffness=.035
settings.air_damping=3
settings.vertex_group_mass=pins.name
settings.pin_stiffness=1
cloth.collision_settings.use_collision=True
cloth.collision_settings.distance_min=.004
cloth.collision_settings.collision_quality=4
cloth.collision_settings.use_self_collision=True
cloth.collision_settings.self_distance_min=.003
cloth.collision_settings.self_friction=4
scene.frame_start=1;scene.frame_end=100
cloth.point_cache.frame_start=1;cloth.point_cache.frame_end=100
scene.render.fps=30
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'ThaleiaLinen-Setup.blend'))
for frame in range(1,101):
    scene.frame_set(frame)
    depsgraph=bpy.context.evaluated_depsgraph_get()
    # Force evaluation in background mode; changing frame alone is insufficient.
    evaluated=obj.evaluated_get(depsgraph)
    _=len(evaluated.data.vertices)
    if frame%10==0:print('DRAPE FRAME',frame,flush=True)
depsgraph=bpy.context.evaluated_depsgraph_get()
settled=bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph),depsgraph=depsgraph)
final=bpy.data.objects.new('Thaleia_Chiton_Settled',settled)
bpy.context.collection.objects.link(final)
obj.hide_render=True;obj.hide_set(True)
sub=final.modifiers.new('Fabric finish','SUBSURF');sub.levels=1
shell=final.modifiers.new('Linen edge thickness','SOLIDIFY');shell.thickness=.0012;shell.offset=0

world=scene.world or bpy.data.worlds.new('Tailoring studio');scene.world=world
world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.16,.19,.22,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.45
for loc,power,size in [((2,-3,4),450,4),((-2,-1,2),180,3),((0,2,3),300,2)]:
    bpy.ops.object.light_add(type='AREA',location=loc)
    light=bpy.context.object;light.data.energy=power;light.data.size=size
    light.rotation_euler=(Vector((0,0,1))-light.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(1.8,-3.4,1.55))
cam=bpy.context.object;cam.data.type='ORTHO';cam.data.ortho_scale=1.65
cam.rotation_euler=(Vector((0,0,.78))-cam.location).to_track_quat('-Z','Y').to_euler()
scene.camera=cam;scene.render.engine='CYCLES';scene.cycles.samples=24
scene.render.resolution_x=850;scene.render.resolution_y=1050;scene.render.resolution_percentage=100
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'ThaleiaLinen-Draped.blend'))
scene.render.filepath=str(OUT/'linen-fit-front.png')
bpy.ops.render.render(write_still=True)
(OUT/'linen-drape.json').write_text(json.dumps({'frames':100,'vertices':len(settled.vertices),'waist_pins':waist_count,'runtime_ready':False},indent=2))
