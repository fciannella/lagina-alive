"""Import the generated carved meshes and build world-space stone materials in Unreal."""

import os
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.project_dir())
SOURCE = ROOT / "ArtSource/Lagina"
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
editing = unreal.MaterialEditingLibrary
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

NOISE = """
struct StoneNoise {
 float hash(float3 p) { return frac(sin(dot(p,float3(127.1,311.7,74.7)))*43758.5453); }
 float noise(float3 p) {
   float3 i=floor(p),f=frac(p); f=f*f*(3-2*f);
   return lerp(lerp(lerp(hash(i),hash(i+float3(1,0,0)),f.x),lerp(hash(i+float3(0,1,0)),hash(i+float3(1,1,0)),f.x),f.y),
     lerp(lerp(hash(i+float3(0,0,1)),hash(i+float3(1,0,1)),f.x),lerp(hash(i+float3(0,1,1)),hash(i+float3(1,1,1)),f.x),f.y),f.z);
 }
};
StoneNoise n;
"""


def expr(mat, cls):
    return editing.create_material_expression(mat, cls)


def scalar(mat, name, default):
    n = expr(mat, unreal.MaterialExpressionScalarParameter)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", default)
    return n


def custom(mat, code, inputs, kind):
    n = expr(mat, unreal.MaterialExpressionCustom)
    n.set_editor_property("code", code)
    n.set_editor_property("output_type", kind)
    pins = []
    for name in inputs:
        p = unreal.CustomInput()
        p.set_editor_property("input_name", name)
        pins.append(p)
    n.set_editor_property("inputs", pins)
    for name, source in inputs.items():
        editing.connect_material_expressions(source, "", n, name)
    return n


def output(node, prop):
    editing.connect_material_property(node, "", prop)


for name, mode in [("M_LaginaStone", 0), ("M_LaginaEarth", 1), ("M_LaginaClay", 2)]:
    path = "/Game/Lagina/Materials/" + name
    mat = (
        assets.load_asset(path)
        if assets.does_asset_exist(path)
        else asset_tools.create_asset(
            name, "/Game/Lagina/Materials", unreal.Material, unreal.MaterialFactoryNew()
        )
    )
    editing.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("tangent_space_normal", False)
    color = expr(mat, unreal.MaterialExpressionVectorParameter)
    color.set_editor_property("parameter_name", "Color")
    color.set_editor_property("default_value", unreal.LinearColor(0.65, 0.62, 0.55, 1))
    pos = expr(mat, unreal.MaterialExpressionWorldPosition)
    normal = expr(mat, unreal.MaterialExpressionVertexNormalWS)
    if mode == 0:
        code = (
            NOISE
            + """float macro=n.noise(P*.018)+.4*n.noise(P*.071);
float vein=pow(saturate(1-abs(sin(P.x*.034+P.y*.016+P.z*.011+4*n.noise(P*.009)))),22);
float grain=n.noise(P*2.4); return Color.rgb*(.94+.075*macro-.040*vein+.022*(grain-.5));"""
        )
        h = "float h=.012*n.noise(P*2.4)+.025*n.noise(P*.14);"
    elif mode == 1:
        code = (
            NOISE
            + """float broad=n.noise(P*.0035);float grit=n.noise(P*.35);
return Color.rgb*(.72+.38*broad+.18*grit);"""
        )
        h = "float h=.08*n.noise(P*.35)+.035*n.noise(P*2.0);"
    else:
        code = NOISE + "return Color.rgb*(.88+.18*n.noise(P*.035)+.05*n.noise(P*.6));"
        h = "float h=.025*n.noise(P*.6);"
    base = custom(
        mat, code, {"P": pos, "Color": color}, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    )
    output(base, unreal.MaterialProperty.MP_BASE_COLOR)
    bump = custom(
        mat,
        NOISE
        + h
        + """
float3 dx=ddx(P),dy=ddy(P);float3 r1=cross(dy,N),r2=cross(N,dx);float det=dot(dx,r1);
return normalize(abs(det)*N-sign(det)*(ddx(h)*r1+ddy(h)*r2));
""",
        {"P": pos, "N": normal},
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    output(bump, unreal.MaterialProperty.MP_NORMAL)
    output(
        scalar(mat, "Roughness", 0.72 if mode == 0 else 0.90), unreal.MaterialProperty.MP_ROUGHNESS
    )
    output(
        scalar(mat, "Specular", 0.23 if mode == 0 else 0.12), unreal.MaterialProperty.MP_SPECULAR
    )
    output(scalar(mat, "Metallic", 0), unreal.MaterialProperty.MP_METALLIC)
    editing.recompile_material(mat)
    assets.save_asset(path)
    unreal.log("LAGINA material: " + path)

material = assets.load_asset("/Game/Lagina/Materials/M_LaginaStone")
mesh_editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
tasks = []
only = os.environ.get("LAGINA_ART_ONLY", "").split(",")
priority={"SM_SouthGatewayColumn":0,"SM_LionSpout":1,"SM_Corinthian":2}
for file in sorted(SOURCE.glob("SM_*.fbx"),key=lambda p:(priority.get(p.stem,3),p.name)):
    if only != [""] and file.stem not in only:
        continue
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(file))
    task.set_editor_property("destination_path", "/Game/Lagina/Architecture")
    task.set_editor_property("destination_name", file.stem)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    options = unreal.FbxImportUI()
    options.set_editor_property("import_mesh", True)
    options.set_editor_property("import_as_skeletal", False)
    options.set_editor_property("import_materials", False)
    options.set_editor_property("import_textures", False)
    options.set_editor_property("automated_import_should_detect_type", False)
    options.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    static = options.get_editor_property("static_mesh_import_data")
    static.set_editor_property("combine_meshes", True)
    static.set_editor_property("auto_generate_collision", False)
    static.set_editor_property("generate_lightmap_u_vs", False)
    static.set_editor_property(
        "normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    )
    static.set_editor_property(
        "normal_generation_method", unreal.FBXNormalGenerationMethod.BUILT_IN
    )
    task.set_editor_property("options", options)
    task.set_editor_property("factory", unreal.FbxFactory())
    tasks.append(task)
asset_tools.import_asset_tasks(tasks)
for task in tasks:
    imported = task.get_editor_property("imported_object_paths")
    if not imported:
        raise RuntimeError("No asset imported: " + task.get_editor_property("filename"))
    for path in imported:
        asset = assets.load_asset(path)
        if isinstance(asset, unreal.StaticMesh):
            for i in range(max(1, asset.get_num_sections(0))):
                asset.set_material(i, material)
            reductions = []
            for fraction, screen in [(1.0, 1.0), (0.40, 0.55), (0.13, 0.22), (0.035, 0.075)]:
                setting = unreal.StaticMeshReductionSettings()
                setting.set_editor_property("percent_triangles", fraction)
                setting.set_editor_property("screen_size", screen)
                reductions.append(setting)
            lods = unreal.StaticMeshReductionOptions()
            lods.set_editor_property("auto_compute_lod_screen_size", False)
            lods.set_editor_property("reduction_settings", reductions)
            # Reimport already rebuilds an existing asset's retained LOD chain.
            # Avoid repeating that expensive reduction if its recipe matches.
            same=mesh_editor.get_lod_count(asset)==len(reductions)
            if same:
                for index,expected in enumerate(reductions):
                    actual=mesh_editor.get_lod_reduction_settings(asset,index)
                    same &= abs(actual.get_editor_property("percent_triangles")-expected.get_editor_property("percent_triangles"))<1e-5
            if not same:
                mesh_editor.set_lods(asset, lods)
            else:
                unreal.log("LAGINA retained matching LODs: "+path)
            assets.save_loaded_asset(asset)
            b = asset.get_bounding_box()
            unreal.log(f"LAGINA mesh {path}: min {b.min} max {b.max}")
unreal.log("LAGINA ART IMPORT COMPLETE")
