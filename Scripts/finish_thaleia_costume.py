"""Drape a teal mantle, add fastenings, and skin the reviewed linen to MetaHuman.

Run after drape_thaleia_chiton.py. This produces an FBX for Unreal import plus
front/back tailoring previews; the garment remains an artistic reconstruction.
"""
from pathlib import Path
import math
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'ArtSource/ThaleiaMetaHuman'
bpy.ops.wm.open_mainfile(filepath=str(OUT/'ThaleiaLinen-Draped.blend'))
scene=bpy.context.scene
rig=next(o for o in scene.objects if o.type=='ARMATURE')
body=bpy.data.objects['Thaleia_Body.001']
tunic=bpy.data.objects['Thaleia_Chiton_Settled']
bpy.data.objects.remove(bpy.data.objects['Thaleia_Chiton_Drape'],do_unlink=True)
for mod in list(tunic.modifiers):tunic.modifiers.remove(mod)
tunic.modifiers.new('Mantle collision', 'COLLISION')
tunic.collision.thickness_outer=.003
tunic.collision.cloth_friction=8
surface=BVHTree.FromPolygons([v.co for v in tunic.data.vertices],
                             [tuple(p.vertices) for p in tunic.data.polygons])
verts=[];faces=[];uv=[];half=48;rows=72
for side in (0,1):
    offset=len(verts)
    for j in range(rows):
        t=j/(rows-1)
        for i in range(half+1):
            # The high shoulder has an armhole; the opposite side stays below
            # the arm. Both panels meet along the low side and below the axilla.
            opening=.18*math.sin(math.pi*max(0,min(1,(t-.80)/.20))) if t>.80 else 0
            a=opening+(math.pi-opening)*i/half
            if side:a=-a
            top=1.115+.275*math.cos(a)
            bottom=.49+.065*math.cos(a+.6)
            z=bottom+(top-bottom)*t
            center=Vector((0,-.025,z));direction=Vector((math.cos(a),math.sin(a),0))
            hit,_,_,_=surface.ray_cast(center+direction*.7,-direction,.7)
            if hit is None:
                hit,_,_,_=surface.find_nearest(center+direction*(.15 if z>1.3 else .23))
                if hit is None:raise RuntimeError('Cannot fit mantle to linen.')
            fold=.009+.005*math.sin(15*a+2.5*t)*math.sin(math.pi*t)
            co=hit+direction*fold
            verts.append(co);uv.append((i/half*.5+side*.5,t))
            if j and i:
                n=offset+j*(half+1)+i;f=(n-half-2,n-half-1,n,n-1)
                faces.append(f if not side else tuple(reversed(f)))
mesh=bpy.data.meshes.new('Mantle cloth');mesh.from_pydata(verts,[],faces);mesh.update()
mantle=bpy.data.objects.new('Thaleia_Mantle_Drape',mesh);bpy.context.collection.objects.link(mantle)
layer=mesh.uv_layers.new(name='GarmentUV')
for p in mesh.polygons:
    for k in p.loop_indices:layer.data[k].uv=uv[mesh.loops[k].vertex_index]
bm=bmesh.new();bm.from_mesh(mesh)
bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00005)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
teal=bpy.data.materials['Ivory linen'].copy();teal.name='Deep teal wool'
teal.diffuse_color=(.018,.085,.090,1)
bsdf=teal.node_tree.nodes.get('Principled BSDF');bsdf.inputs['Base Color'].default_value=teal.diffuse_color
bsdf.inputs['Roughness'].default_value=.9
mesh.materials.append(teal)
for p in mesh.polygons:p.use_smooth=True
pins=mantle.vertex_groups.new(name='Mantle shoulder and belt')
for v in mesh.vertices:
    a=math.atan2(v.co.y+.025,v.co.x)
    top=1.115+.275*math.cos(a)
    if abs(v.co.z-1.00)<.009 or v.co.z>top-.018:pins.add([v.index],1,'REPLACE')
cloth=mantle.modifiers.new('Wool settling','CLOTH');s=cloth.settings
s.quality=8;s.mass=.28;s.tension_stiffness=25;s.compression_stiffness=25
s.shear_stiffness=10;s.bending_stiffness=.07;s.air_damping=4;s.vertex_group_mass=pins.name
c=cloth.collision_settings;c.use_collision=True;c.distance_min=.003;c.collision_quality=4
c.use_self_collision=True;c.self_distance_min=.003;c.self_friction=5
cloth.point_cache.frame_start=1;cloth.point_cache.frame_end=75
scene.frame_end=75;scene.frame_set(1)
for f in range(1,76):
    scene.frame_set(f);dg=bpy.context.evaluated_depsgraph_get();evaluated=mantle.evaluated_get(dg)
    _=len(evaluated.data.vertices)
    if f%15==0:print('MANTLE FRAME',f,flush=True)
settled=bpy.data.meshes.new_from_object(mantle.evaluated_get(dg),depsgraph=dg)
# Resolve small offline solver penetrations against the inner linen layer.
# This is done before skinning so both the render and FBX share the correction.
for vertex in settled.vertices:
    for _ in range(3):
        hit,normal,_,distance=surface.find_nearest(vertex.co)
        if hit is None:break
        separation=(vertex.co-hit).dot(normal)
        if separation>=.005:break
        vertex.co += normal*(.005-separation)
settled.update()
wrap=bpy.data.objects.new('Thaleia_Mantle',settled);bpy.context.collection.objects.link(wrap)
bpy.data.objects.remove(mantle,do_unlink=True)
for mod in list(tunic.modifiers):tunic.modifiers.remove(mod)
made=[tunic,wrap]

def mat(name,color,roughness,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*color,1)
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=roughness;p.inputs['Metallic'].default_value=metal
    return m
leather=mat('Warm leather',(.085,.043,.018),.7)
bronze=mat('Aged bronze',(.34,.19,.065),.35,.75)
# A narrow belt rests on the outer cloth rather than intersecting it.
outer=BVHTree.FromPolygons([v.co for v in wrap.data.vertices],
                           [tuple(p.vertices) for p in wrap.data.polygons])
for ring in range(2):
    curve=bpy.data.curves.new('Leather girdle','CURVE');curve.dimensions='3D'
    curve.bevel_depth=.0032;curve.bevel_resolution=3
    spline=curve.splines.new('POLY');spline.points.add(127)
    for i,p in enumerate(spline.points):
        a=i*math.tau/128;z=1.002+ring*.005
        center=Vector((0,-.025,z));direction=Vector((math.cos(a),math.sin(a),0))
        hit,_,_,_=outer.ray_cast(center+direction*.5,-direction,.5)
        base,_,_,_=surface.ray_cast(center+direction*.5,-direction,.5)
        if hit is None or (base is not None and (base-center).length>(hit-center).length):hit=base
        point=(hit if hit is not None else center+direction*.17)+direction*.004
        p.co=(*point,1)
    spline.use_cyclic_u=True
    o=bpy.data.objects.new('Thaleia_Girdle',curve);bpy.context.collection.objects.link(o);curve.materials.append(leather)
    bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
    bpy.ops.object.convert(target='MESH');made.append(bpy.context.object)
for x in [-.14,.145]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=1,location=(x,-.023,1.395))
    pin=bpy.context.object;pin.name='Thaleia_BronzePin';pin.scale=(.012,.015,.003)
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True);pin.data.materials.append(bronze);made.append(pin)

# Transfer torso weights from the exported body. The skirt uses smooth shared
# leg influences, and the mantle takes its weights from the linen beneath it.
tree=KDTree(len(body.data.vertices))
for v in body.data.vertices:tree.insert(v.co,v.index)
tree.balance();group_names={g.index:g.name for g in body.vertex_groups}
def weights(co):
    if co.z<.94:
        leg=max(0,min(.84,(.96-co.z)/.58));left=.5+.5*math.tanh(co.x/.12)
        calf=max(0,min(.35,(.5-co.z)/.45))
        return {'pelvis':1-leg,'thigh_l':leg*left*(1-calf),'thigh_r':leg*(1-left)*(1-calf),
                'calf_l':leg*left*calf,'calf_r':leg*(1-left)*calf}
    result={}
    for _,index,distance in tree.find_n(co,12):
        factor=1/max(.01,distance)**2
        for g in body.data.vertices[index].groups:
            name=group_names[g.group]
            if name in rig.data.bones:result[name]=result.get(name,0)+g.weight*factor
    result=dict(sorted(result.items(),key=lambda kv:-kv[1])[:8]);total=sum(result.values())
    return {n:w/total for n,w in result.items()}
cloth_tree=None
for o in made:
    bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
    if o in (tunic,wrap):
        smooth=o.modifiers.new('Fabric finish','SUBSURF');smooth.levels=1
        bpy.ops.object.modifier_apply(modifier=smooth.name)
        shell=o.modifiers.new('Fabric edge thickness','SOLIDIFY');shell.thickness=.0012;shell.offset=0
        bpy.ops.object.modifier_apply(modifier=shell.name)
    o.vertex_groups.clear()
    for bone in rig.data.bones:o.vertex_groups.new(name=bone.name)
    for v in o.data.vertices:
        if o==wrap and cloth_tree:
            w={}
            for _,idx,distance in cloth_tree.find_n(v.co,8):
                factor=1/max(.008,distance)**2
                for group in tunic.data.vertices[idx].groups:
                    name=tunic.vertex_groups[group.group].name
                    w[name]=w.get(name,0)+group.weight*factor
            w=dict(sorted(w.items(),key=lambda item:-item[1])[:8])
            total=sum(w.values());w={name:value/total for name,value in w.items()}
        else:
            w={'spine_05':1} if 'BronzePin' in o.name else weights(v.co)
        for name,value in w.items():o.vertex_groups[name].add([v.index],value,'REPLACE')
    o.parent=rig;o.matrix_parent_inverse=rig.matrix_world.inverted()
    mod=o.modifiers.new('MetaHuman skeleton','ARMATURE');mod.object=rig
    for p in o.data.polygons:p.use_smooth=True
    if o==tunic:
        cloth_tree=KDTree(len(tunic.data.vertices))
        for v in tunic.data.vertices:cloth_tree.insert(v.co,v.index)
        cloth_tree.balance()

scene.render.filepath=str(OUT/'costume-fit-front.png');bpy.ops.render.render(write_still=True)
cam=scene.camera;cam.location=(-1.8,3.4,1.55)
cam.rotation_euler=(Vector((0,0,.78))-cam.location).to_track_quat('-Z','Y').to_euler()
scene.render.filepath=str(OUT/'costume-fit-back.png');bpy.ops.render.render(write_still=True)
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True)
for o in made:o.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.export_scene.fbx(filepath=str(OUT/'ThaleiaCostume.fbx'),use_selection=True,object_types={'ARMATURE','MESH'},
                        add_leaf_bones=False,bake_anim=False,axis_forward='-Y',axis_up='Z',use_mesh_modifiers=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'ThaleiaCostume.blend'))
print('THALEIA COSTUME EXPORTED',flush=True)
