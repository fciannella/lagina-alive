"""Refine the existing costume for walking without rerunning cloth draping.

The lower chiton follows the nearest leg more decisively, leaving space for
strides. The mantle follows the linen with enough separation to avoid flicker.
"""
from pathlib import Path
import math
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree

root=Path(__file__).resolve().parents[1]/'ArtSource/ThaleiaMetaHuman'
bpy.ops.wm.open_mainfile(filepath=str(root/'ThaleiaCostume.blend'))
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
tunic=bpy.data.objects['Thaleia_Chiton_Settled']
wrap=bpy.data.objects['Thaleia_Mantle']
for vertex in tunic.data.vertices:
    co=vertex.co
    if co.z>=.94: continue
    leg=max(0,min(.98,(.96-co.z)/.58))
    left=.5+.5*math.tanh(co.x/.045)
    # Below the knee, follow the calf rather than dragging the hem with the
    # thigh. The weaker calf blend exposed skin through the skirt on strides.
    calf=max(0,min(1,(.55-co.z)/.18))
    weights={'pelvis':1-leg,'thigh_l':leg*left*(1-calf),'thigh_r':leg*(1-left)*(1-calf),
             'calf_l':leg*left*calf,'calf_r':leg*(1-left)*calf}
    for group in [g.group for g in vertex.groups]: tunic.vertex_groups[group].remove([vertex.index])
    for name,value in weights.items():tunic.vertex_groups[name].add([vertex.index],value,'REPLACE')

surface=BVHTree.FromPolygons([v.co for v in tunic.data.vertices],
    [tuple(p.vertices) for p in tunic.data.polygons])
tree=KDTree(len(tunic.data.vertices))
for v in tunic.data.vertices:tree.insert(v.co,v.index)
tree.balance()
for vertex in wrap.data.vertices:
    co=vertex.co
    direction=Vector((co.x,co.y+.025,0)).normalized()
    # Preserve the folds, placing the outer layer clear of the inner layer.
    hit,normal,_,distance=surface.find_nearest(co)
    if hit is not None:
        if normal.dot(direction)<0:normal=-normal
        gap=(co-hit).dot(normal)
        if gap<.014:co+=normal*(.014-gap)
    weights={}
    for _,idx,distance in tree.find_n(co,8):
        factor=1/max(.008,distance)**2
        for group in tunic.data.vertices[idx].groups:
            name=tunic.vertex_groups[group.group].name
            weights[name]=weights.get(name,0)+group.weight*factor
    weights=dict(sorted(weights.items(),key=lambda item:-item[1])[:8])
    total=sum(weights.values())
    for group in [g.group for g in vertex.groups]:wrap.vertex_groups[group].remove([vertex.index])
    for name,value in weights.items():wrap.vertex_groups[name].add([vertex.index],value/total,'REPLACE')

made=[o for o in bpy.context.scene.objects if o.type=='MESH' and o.parent==rig]
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True)
for o in made:o.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.export_scene.fbx(filepath=str(root/'ThaleiaCostume.fbx'),use_selection=True,
    object_types={'ARMATURE','MESH'},add_leaf_bones=False,bake_anim=False,
    axis_forward='-Y',axis_up='Z',use_mesh_modifiers=True)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'ThaleiaCostume-Motion.blend'))
print('THALEIA MOTION COSTUME EXPORTED',flush=True)
