"""Blender: manufacture dressed stone with millimetre bevels for the entrance.

Surface finish is interpretive. The measured footprint and circulation stay in
LaginaLayout.json; these meshes replace only the visible faces of its masonry.
"""
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "ArtSource/Portico"
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.context.scene.unit_settings.system = "METRIC"
bpy.context.scene.unit_settings.scale_length = 1

for name, dimensions, bevel in [
    ("SM_PorticoAshlar", (1.348, .055, .463), .003),
    ("SM_PorticoPaver", (1, 1, .035), .003),
]:
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    modifier = obj.modifiers.new("Dressed edges 3mm", "BEVEL")
    modifier.width = bevel
    modifier.segments = 3
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    for face in obj.data.polygons:
        face.use_smooth = True
    modifier = obj.modifiers.new("Planar stone faces", "WEIGHTED_NORMAL")
    modifier.keep_sharp = True
    modifier.weight = 50
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.ops.export_scene.fbx(
        filepath=str(OUT / (name + ".fbx")), use_selection=True,
        object_types={"MESH"}, apply_unit_scale=True, axis_forward="-Y",
        axis_up="Z", mesh_smooth_type="FACE", bake_anim=False,
    )
    print(f"PORTICO {name}: {len(obj.data.polygons)} polygons")
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "PorticoStone.blend"))
