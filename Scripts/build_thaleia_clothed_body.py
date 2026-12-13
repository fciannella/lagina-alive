"""Omit the skin concealed by Thaleia's long chiton, retaining Epic UVs/weights.

Run with Blender. A separate body mesh prevents legs piercing the skinned
skirt. The complete source MetaHuman body remains untouched.
"""
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix

root = Path(__file__).resolve().parents[1]
out = root / 'ArtSource/ThaleiaMetaHuman'
bpy.ops.wm.open_mainfile(filepath=str(out / 'ThaleiaBody.blend'))
body = next(o for o in bpy.context.scene.objects if o.type == 'MESH')
rig = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
world = body.matrix_world.copy()
body.parent = None
body.matrix_world = Matrix.Identity(4)
body.data.transform(world)
for modifier in list(body.modifiers):
    body.modifiers.remove(modifier)

# Preserve ankles/feet, the exposed upper chest/neck and arms/hands.
# Covered calf skin is omitted too: the skinned hem can cross it on strides.
bm = bmesh.new()
bm.from_mesh(body.data)
hidden = [v for v in bm.verts if .23 < v.co.z < 1.295
          and not (v.co.z > .75 and abs(v.co.x) > .19)]
bmesh.ops.delete(bm, geom=hidden, context='VERTS')
bm.to_mesh(body.data)
bm.free()
body.name = 'Thaleia_ClothedBody'
body.parent = rig
body.matrix_parent_inverse = rig.matrix_world.inverted()
modifier = body.modifiers.new('MetaHuman skeleton', 'ARMATURE')
modifier.object = rig
bpy.ops.object.select_all(action='DESELECT')
rig.select_set(True)
body.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.export_scene.fbx(filepath=str(out / 'ThaleiaClothedBody.fbx'),
    use_selection=True, object_types={'ARMATURE','MESH'}, add_leaf_bones=False,
    bake_anim=False, axis_forward='-Y', axis_up='Z', use_mesh_modifiers=True)
print('THALEIA CLOTHED BODY EXPORTED', len(body.data.vertices), flush=True)
