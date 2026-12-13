"""Unreal Editor: import the entrance stone kit and its CC0 PBR material.

Run with -ExecutePythonScript. Does not rebuild the rest of the sanctuary art.
Runtime marble: ambientCG Marble012, CC0; provenance is beside the source maps.
"""
from pathlib import Path
import unreal

ROOT = Path(unreal.Paths.project_dir()) / "ArtSource/Portico"
DEST = "/Game/Lagina/Portico"
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
api = unreal.AssetToolsHelpers.get_asset_tools()
edit = unreal.MaterialEditingLibrary
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

textures = {}
for kind in ["Color", "Roughness", "NormalDX"]:
    task = unreal.AssetImportTask()
    task.filename = str(ROOT / "Marble012" / f"Marble012_2K-JPG_{kind}.jpg")
    task.destination_path = DEST + "/Textures"
    task.destination_name = "T_PorticoMarble" + kind
    task.automated = True
    task.replace_existing = True
    task.save = True
    api.import_asset_tasks([task])
    tex = unreal.load_asset(task.destination_path + "/" + task.destination_name)
    assert tex, kind
    tex.set_editor_property("srgb", kind == "Color")
    if kind == "NormalDX":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    elif kind == "Roughness":
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    assets.save_loaded_asset(tex)
    textures[kind] = tex

path = DEST + "/M_PorticoMarble"
mat = unreal.load_asset(path) if assets.does_asset_exist(path) else api.create_asset(
    "M_PorticoMarble", DEST, unreal.Material, unreal.MaterialFactoryNew())
edit.delete_all_material_expressions(mat)
mat.set_editor_property("used_with_instanced_static_meshes", True)
mat.set_editor_property("tangent_space_normal", False)

def node(cls):
    return edit.create_material_expression(mat, cls)

def scalar(name, value):
    n = node(unreal.MaterialExpressionScalarParameter)
    n.set_editor_property("parameter_name", name)
    n.set_editor_property("default_value", value)
    return n

def custom(code, inputs, output_type):
    n = node(unreal.MaterialExpressionCustom)
    n.set_editor_property("code", code)
    n.set_editor_property("output_type", output_type)
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    n.set_editor_property("inputs", pins)
    for name, source in inputs.items():
        assert edit.connect_material_expressions(source, "", n, name)
    return n

pos = node(unreal.MaterialExpressionWorldPosition)
normal = node(unreal.MaterialExpressionVertexNormalWS)
random = node(unreal.MaterialExpressionPerInstanceRandom)
size = scalar("TextureSizeCm", 160)
color = node(unreal.MaterialExpressionVectorParameter)
color.set_editor_property("parameter_name", "Color")
color.set_editor_property("default_value", unreal.LinearColor(.88, .875, .855, 1))
objects = {}
for kind, texture in textures.items():
    objects[kind] = node(unreal.MaterialExpressionTextureObject)
    objects[kind].set_editor_property("texture", texture)

projection = """
float3 n=normalize(N), w=pow(abs(n),8); w/=max(dot(w,1),.00001);
float3 p=P/max(Size,1)+float3(Seed*7.13,Seed*11.71,Seed*3.17);
"""
base = custom(projection + """
float3 c=Texture2DSample(T,TSampler,p.yz).rgb*w.x
        +Texture2DSample(T,TSampler,p.xz).rgb*w.y
        +Texture2DSample(T,TSampler,p.xy).rgb*w.z;
// Clean white marble: retain only faint mineral variation from the source.
// Grey veins must not become the stone's base colour. Roughness and normals
// carry the close-up surface detail; light and geometry provide the shading.
float mineral=dot(c,float3(.2126,.7152,.0722));
float whiteVariation=1+(mineral-.5)*.045;
return Color.rgb*whiteVariation*lerp(.992,1.008,Seed);
""", {"P":pos,"N":normal,"Size":size,"Seed":random,"T":objects["Color"],"Color":color}, unreal.CustomMaterialOutputType.CMOT_FLOAT3)
assert edit.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
rough = custom(projection + """
float r=Texture2DSample(T,TSampler,p.yz).r*w.x
       +Texture2DSample(T,TSampler,p.xz).r*w.y
       +Texture2DSample(T,TSampler,p.xy).r*w.z;
return clamp(Roughness+(r-.5)*.18,.24,.86);
""", {"P":pos,"N":normal,"Size":size,"Seed":random,"T":objects["Roughness"],"Roughness":scalar("Roughness",.49)}, unreal.CustomMaterialOutputType.CMOT_FLOAT1)
assert edit.connect_material_property(rough,"",unreal.MaterialProperty.MP_ROUGHNESS)
bump = custom(projection + """
float2 a=Texture2DSample(T,TSampler,p.yz).rg*2-1;
float2 b=Texture2DSample(T,TSampler,p.xz).rg*2-1;
float2 c=Texture2DSample(T,TSampler,p.xy).rg*2-1;
float3 du=float3(1,0,0)-n*n.x, dv=float3(0,1,0)-n*n.y, dw=float3(0,0,1)-n*n.z;
float3 perturb=(a.x*dv+a.y*dw)*w.x+(b.x*du+b.y*dw)*w.y+(c.x*du+c.y*dv)*w.z;
return normalize(n+perturb*Strength);
""", {"P":pos,"N":normal,"Size":size,"Seed":random,"T":objects["NormalDX"],"Strength":scalar("NormalStrength",.12)}, unreal.CustomMaterialOutputType.CMOT_FLOAT3)
assert edit.connect_material_property(bump,"",unreal.MaterialProperty.MP_NORMAL)
assert edit.connect_material_property(scalar("Specular",.4),"",unreal.MaterialProperty.MP_SPECULAR)
edit.recompile_material(mat)
assets.save_loaded_asset(mat)

for file in ROOT.glob("SM_Portico*.fbx"):
    options = unreal.FbxImportUI()
    options.import_mesh = True
    options.import_as_skeletal = False
    options.import_materials = False
    options.import_textures = False
    options.automated_import_should_detect_type = False
    options.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    data = options.static_mesh_import_data
    data.combine_meshes = True
    data.auto_generate_collision = False
    data.generate_lightmap_u_vs = False
    data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task = unreal.AssetImportTask()
    task.filename = str(file)
    task.destination_path = "/Game/Lagina/Architecture"
    task.destination_name = file.stem
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = options
    task.factory = unreal.FbxFactory()
    api.import_asset_tasks([task])
    mesh = unreal.load_asset(task.destination_path + "/" + task.destination_name)
    assert mesh, file.name
    mesh.set_material(0, mat)
    assets.save_loaded_asset(mesh)
    unreal.log(f"PORTICO {mesh.get_name()} bounds {mesh.get_bounding_box()}")
unreal.log("PORTICO IMPORT COMPLETE")
