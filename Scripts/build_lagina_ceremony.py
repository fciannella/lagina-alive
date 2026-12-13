"""Original ceremony props. Run with Blender --background --python this_file.

Fruit is modelled, not a scan: asymmetry, a hollow six-lobed calyx and original
2K colour/roughness/normal maps. Nothing here claims a locally attested offering.
"""
from pathlib import Path
import bpy, math, json
import numpy as np
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]/'ArtSource/Ceremony'
ROOT.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)

def material(name,color,rough=.5,metal=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
    return m

rind=material('PomegranateRind',(.32,.012,.02),.38)
calyx=material('PomegranateCalyx',(.20,.065,.018),.72)
wood=material('TorchWood',(.08,.032,.012),.8)
bronze=material('CeremonialBronze',(.42,.23,.075),.32,.85)
char=material('CharredLinen',(.035,.018,.008),.95)

# Maps use continuous spherical coordinates: no painted seam at longitude zero.
N=2048
u,v=np.meshgrid(np.arange(N,dtype=np.float32)/N,np.arange(N,dtype=np.float32)/N)
a=u*2*np.pi;t=v*np.pi
x=np.sin(t)*np.cos(a);y=np.sin(t)*np.sin(a);z=np.cos(t)
def noise(scale,seed):
    rng=np.random.default_rng(seed);s=np.zeros_like(x)
    for i in range(7):
        q=rng.normal(size=3);q=q/np.linalg.norm(q)*scale
        s+=np.sin(x*q[0]+y*q[1]+z*q[2]+rng.random()*6.28)
    return s/7
broad=noise(7,18);mottle=noise(43,27);fine=noise(460,56);grain=noise(1700,31)
blush=np.clip(.6+broad*1.7+mottle*.35,0,1)
red=np.array([.48,.075,.09]);gold=np.array([.78,.46,.20])
c=gold[None,None,:]*(1-blush[:,:,None])+red[None,None,:]*blush[:,:,None]
pores=np.maximum(0,-fine-.2)*2
c*=np.clip(1+mottle[:,:,None]*.25+grain[:,:,None]*.08-pores[:,:,None]*.22,.55,1.2)
# A few tiny tan lenticels and organic surface marks, not uniform polka dots.
flecks=np.clip((fine-.40)*11,0,1)*(np.clip(mottle+1,0,1))
c=c*(1-flecks[:,:,None]*.35)+np.array([.75,.5,.25])*flecks[:,:,None]*.35
rough=np.clip(.35+mottle*.08+pores*.12+grain*.025,.23,.58)
h=fine*.00002+grain*.000009+mottle*.00003
du=(np.roll(h,-1,1)-np.roll(h,1,1))*N/(2*.28*np.maximum(np.sin(t),.12))
dv=(np.roll(h,-1,0)-np.roll(h,1,0))*N/(2*.14)
normal=np.stack([-du,dv,np.ones_like(du)],-1);normal/=np.linalg.norm(normal,axis=2)[:,:,None]
def save_map(name,rgb):
    if rgb.ndim==2:rgb=np.repeat(rgb[:,:,None],3,axis=2)
    rgba=np.concatenate([rgb,np.ones((N,N,1),np.float32)],axis=2).astype(np.float32)
    im=bpy.data.images.new(name,width=N,height=N,alpha=True)
    im.pixels.foreach_set(rgba.ravel());im.filepath_raw=str(ROOT/(name+'.png'));im.file_format='PNG';im.save()
save_map('T_PomegranateColor',np.clip(c,0,1))
save_map('T_PomegranateRoughness',rough)
save_map('T_PomegranateNormal',normal*.5+.5)

def mesh(name,verts,faces,mat,uv=None):
    m=bpy.data.meshes.new(name);m.from_pydata(verts,[],faces);m.update()
    o=bpy.data.objects.new(name,m);bpy.context.collection.objects.link(o);o.data.materials.append(mat)
    for p in m.polygons:p.use_smooth=True
    if uv:
        layer=m.uv_layers.new(name='UVMap')
        for p in m.polygons:
            for li,co in zip(p.loop_indices,uv[p.index]):layer.data[li].uv=co
    return o

verts=[];faces=[];uv=[];rings=80;segments=128
for j in range(rings+1):
    theta=math.pi*j/rings
    for i in range(segments+1):
        phi=2*math.pi*i/segments
        r=.044*math.sin(theta)**.83*(1+.023*math.cos(6*phi)*math.sin(theta)**2)
        r*=1+.016*math.sin(3*phi+theta*2)
        zz=.043*math.cos(theta)+.044+.0013*math.sin(phi*2)*math.sin(theta)
        verts.append((r*math.cos(phi),r*math.sin(phi)*.97,zz))
for j in range(rings):
    for i in range(segments):
        k=j*(segments+1)+i;faces.append((k,k+1,k+segments+2,k+segments+1))
        uv.append([(i/segments,1-j/rings),((i+1)/segments,1-j/rings),((i+1)/segments,1-(j+1)/rings),(i/segments,1-(j+1)/rings)])
fruit=mesh('Fruit',verts,faces,rind,uv)
# Calyx bowl, open at the top, six uneven curled sepals with real thickness.
cv=[];cf=[];S=96
for j in range(9):
    f=j/8
    for i in range(S):
        a=i*2*math.pi/S;lobes=max(0,math.cos(a*6))**1.5
        uneven=1+.16*math.sin(a*2+.8)+.12*math.sin(a*3-1)
        radius=.006+f*.003+f*f*lobes*.0025*uneven
        zz=.087+f*(.005+lobes*.006*uneven)
        curl=a+f*f*.11*math.sin(a*3)
        cv.append((radius*math.cos(curl),radius*math.sin(curl),zz))
for j in range(8):
    for i in range(S):cf.append((j*S+i,j*S+(i+1)%S,(j+1)*S+(i+1)%S,(j+1)*S+i))
crown=mesh('Calyx',cv,cf,calyx);sol=crown.modifiers.new('Papery thickness','SOLIDIFY');sol.thickness=.00045
def cylinder(name,start,end,radius,mat,vertices=32):
    d=Vector(end)-Vector(start)
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=radius,depth=d.length,location=(Vector(start)+Vector(end))/2)
    o=bpy.context.object;o.name=name;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();o.data.materials.append(mat)
    bevel=o.modifiers.new('Soft edges','BEVEL');bevel.width=radius*.15;bevel.segments=3
    for p in o.data.polygons:p.use_smooth=True
    return o
stem=cylinder('Stem',(0,0,.0005),(0,0,.003),.003,calyx)

def export(name,objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.export_scene.fbx(filepath=str(ROOT/(name+'.fbx')),use_selection=True,object_types={'MESH'},apply_unit_scale=True,add_leaf_bones=False,bake_anim=False,axis_forward='-Y',axis_up='Z')
export('SM_Pomegranate',[fruit,crown,stem])

torch=[]
torch.append(cylinder('Wooden haft',(0,0,-.28),(0,0,.57),.018,wood))
for i in range(7):
    a=i*math.tau/7
    torch.append(cylinder('Bound wood',(math.cos(a)*.021,math.sin(a)*.021,.44),(math.cos(a)*.025,math.sin(a)*.025,.66),.012,char))
for z in [.43,.48,.53,.57]:torch.append(cylinder('Bronze binding',(0,0,z-.007),(0,0,z+.007),.038,bronze))
export('SM_ProcessionTorch',torch)
key=[]
key.append(cylinder('Key shank',(0,0,-.06),(0,0,.43),.009,bronze))
key.append(cylinder('Key bend',(0,0,.43),(.12,0,.43),.009,bronze))
key.append(cylinder('Key bit',(.12,0,.43),(.12,0,.35),.009,bronze))
for z in [.08,.10]:key.append(cylinder('Collar',(0,0,z-.005),(0,0,z+.005),.014,bronze))
bpy.ops.mesh.primitive_torus_add(major_segments=48,minor_segments=12,major_radius=.044,minor_radius=.008,location=(0,0,-.10),rotation=(math.pi/2,0,0))
o=bpy.context.object;o.name='Key ring';o.data.materials.append(bronze);key.append(o)
export('SM_ProcessionKey',key)
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'CeremonyProps.blend'))
(ROOT/'provenance.json').write_text(json.dumps({'origin':'Original procedural model; not a photogrammetric scan','generator':'Scripts/build_lagina_ceremony.py','fruit':'Pomegranate; about 9.8 cm including calyx. Original 2K normal/roughness maps; 1254px AI-generated rind colour (texture-generation.json records method and full prompt). Procedural colour is retained as fallback source.','key':'Interpretive bent bronze temple key, not an archaeological replica','ritual':'Night staging and pomegranates are creative choices, not attested details of the Lagina procession','characters':'Existing MetaHuman base for the key-bearer; separate ceremonial variants of four existing population meshes with deeper folds and foot-bone-weighted sandals. Original supporting cast and Thaleia assets remain unchanged.'},indent=2))
print('CEREMONY ASSETS COMPLETE')
