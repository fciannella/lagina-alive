"""Create original procedural night-sky and animated flame materials in Unreal.

No downloaded textures. Run UnrealEditor-Cmd with -ExecutePythonScript.
"""
import unreal

DEST = "/Game/Lagina/Lighting"
assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
api = unreal.AssetToolsHelpers.get_asset_tools()
edit = unreal.MaterialEditingLibrary


def material(name, additive=False):
    mat = unreal.load_asset(f"{DEST}/{name}")
    if not mat:
        mat = api.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
    edit.delete_all_material_expressions(mat)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE if additive else unreal.BlendMode.BLEND_OPAQUE)
    return mat


def node(mat, cls, **properties):
    result = edit.create_material_expression(mat, cls)
    for key, value in properties.items():
        result.set_editor_property(key, value)
    return result


def custom(mat, code, inputs, output):
    result = node(mat, unreal.MaterialExpressionCustom, code=code, output_type=output)
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    result.set_editor_property("inputs", pins)
    for name, source in inputs.items():
        assert edit.connect_material_expressions(source, "", result, name)
    return result


def save(mat):
    edit.layout_material_expressions(mat)
    edit.recompile_material(mat)
    assets.save_loaded_asset(mat)


flame = material("M_TorchFlame", additive=True)
uv = node(flame, unreal.MaterialExpressionTextureCoordinate)
time = node(flame, unreal.MaterialExpressionTime)
seed = node(flame, unreal.MaterialExpressionScalarParameter, parameter_name="Seed", default_value=0.0)
fire = custom(flame, r"""
struct Noise {
    float hash(float2 p) { return frac(sin(dot(p,float2(127.1,311.7)))*43758.5453); }
    float value(float2 p) {
        float2 i=floor(p), f=frac(p); f=f*f*(3-2*f);
        return lerp(lerp(hash(i),hash(i+float2(1,0)),f.x),lerp(hash(i+float2(0,1)),hash(i+1),f.x),f.y);
    }
    float fbm(float2 p) { return .57*value(p)+.28*value(p*2.07)+.15*value(p*4.13); }
};
Noise n;
float y=1-UV.y, x=(UV.x-.5)*2, t=Time*1.5+Seed;
float turbulence=n.fbm(float2(x*4+Seed,y*5-t*3));
float bend=.18*y*sin(y*8-t*2)+.12*y*sin(t*3+Seed);
float width=.40*pow(saturate(1-y),.7)+.12*turbulence;
float body=saturate((width-abs(x-bend)+(turbulence-.5)*.32)/.22);
body*=smoothstep(0,.09,y)*(1-smoothstep(.60+.3*turbulence,1,y));
float tongues=n.fbm(float2(x*9+Seed,y*10-t*4));
float heat=body*saturate(1-y*.6)*( .55+.55*tongues);
float3 color=lerp(float3(1,.085,.004),float3(1,.62,.16),saturate(heat*1.8));
color=lerp(color,float3(1,.87,.53),saturate((heat-.65)*4));
return color*heat*22;
""", {"UV": uv, "Time": time, "Seed": seed}, unreal.CustomMaterialOutputType.CMOT_FLOAT3)
edit.connect_material_property(fire, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
opacity = node(flame, unreal.MaterialExpressionConstant, r=1.0)
edit.connect_material_property(opacity, "", unreal.MaterialProperty.MP_OPACITY)
save(flame)

sky = material("M_NightSky")
sky.set_editor_property("is_sky", True)
position = node(sky, unreal.MaterialExpressionWorldPosition)
camera = node(sky, unreal.MaterialExpressionCameraPositionWS)
moon = node(sky, unreal.MaterialExpressionVectorParameter, parameter_name="MoonDirection",
            default_value=unreal.LinearColor(-.695, -.486, .53, 0))
stars = custom(sky, r"""
float3 d=normalize(P-Camera), m=normalize(Moon);
float horizon=pow(1-saturate(d.z),4);
float3 color=lerp(float3(.0025,.005,.012),float3(.014,.022,.038),horizon);
// Stable spherical star field; derivative antialiasing avoids sparkling pixels.
float2 uv=float2(atan2(d.y,d.x)/6.2831853+.5,acos(clamp(d.z,-1,1))/3.14159265);
float2 grid=uv*float2(680,340), id=floor(grid), cell=frac(grid)-.5;
float h=frac(sin(dot(id,float2(127.1,311.7)))*43758.5453);
float h2=frac(sin(dot(id,float2(269.5,183.3)))*23174.313);
float radius=length(cell-float2(h-.5,h2-.5)*.5);
float aa=max(length(fwidth(grid)),.04);
float star=(1-smoothstep(.004,.004+aa*.7,radius));
star*=step(.993,h)*smoothstep(.02,.22,d.z);
color+=star*lerp(float3(.65,.77,1),float3(1,.85,.64),h2)*(.15+2*pow(h2,10));
// Moon angular diameter .75 degrees, aligned with the directional light.
float angle=acos(clamp(dot(d,m),-1,1)), r=.006545;
float edge=max(length(fwidth(d)),.00002);
float disk=1-smoothstep(r-edge,r+edge,angle);
float3 right=normalize(cross(m,float3(0,0,1))), up=cross(right,m);
float2 q=float2(dot(d,right),dot(d,up))/r;
float maria=.76+.12*sin(q.x*7+sin(q.y*9))+.06*sin(q.y*17-q.x*11);
float relief=sqrt(saturate(1-dot(q,q)));
color+=disk*float3(1,.94,.82)*maria*(.3+.7*relief)*12;
color+=float3(.02,.027,.04)*exp(-angle*35);
return color;
""", {"P": position, "Camera": camera, "Moon": moon}, unreal.CustomMaterialOutputType.CMOT_FLOAT3)
edit.connect_material_property(stars, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
save(sky)
unreal.log("LAGINA LIGHTING MATERIALS READY")
