"""Separate ceremonial variants of the existing cast; preserve all source people.

Deepen hanging folds without moving the bind skeleton, and add fitted leather
sandals. These are comparative ancient garments, not documented Lagina uniforms.
"""
from pathlib import Path
import bpy,math
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'ArtSource/Ceremony/People';OUT.mkdir(parents=True,exist_ok=True)
for name in ['RobedMan','ElderMan','VisitorWoman','Attendant']:
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/f'ArtSource/Population/{name}/{name}.blend'))
    rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
    for o in meshes:
        if not any(s in o.name for s in ['_Chiton','_Himation']):continue
        for v in o.data.vertices:
            x,y,z=v.co;angle=math.atan2(y+.025,x)
            if '_Chiton' in o.name:
                # Hanging linen folds are deeper toward the hem, restrained at the waist.
                skirt=max(0,min(1,(1.02-z)/.65))
                phase=angle*19+math.sin(angle*3)*.65+z*1.7
                ripple=.5+.35*math.cos(phase)+.15*math.cos(phase*2+.7)
                d=.019*skirt*ripple
                waist=math.exp(-((z-1.08)/.17)**2)
                d+=.005*waist*(.5+.5*math.sin(z*88+angle*4))
                v.co.x+=math.cos(angle)*d;v.co.y+=math.sin(angle)*d
            else:
                # Diagonal folds gather toward the shoulder fastener.
                fade=max(0,min(1,(1.47-z)/.35))
                d=.014*fade*(.5+.5*math.sin(z*47+x*29+math.sin(x*9)))
                v.co.y+=(-1 if y<-.025 else 1)*d
        o.data.update()
    # Sandals follow foot bones; simple straps, no modern sole profile.
    body=bpy.data.objects[name];leather=next(m for m in bpy.data.materials if 'Leather' in m.name)
    for side,bone in [(-1,'foot_r'),(1,'foot_l')]:
        foot=[v.co.copy() for v in body.data.vertices if v.co.x*side>0 and v.co.z<.09]
        if not foot:continue
        lo=Vector(tuple(min(v[i] for v in foot) for i in range(3)));hi=Vector(tuple(max(v[i] for v in foot) for i in range(3)))
        cx=(lo.x+hi.x)/2;cy=(lo.y+hi.y)/2;rx=(hi.x-lo.x)/2+.006;ry=(hi.y-lo.y)/2+.006
        vs=[];fs=[]
        for z in [.002,.008]:
            for j in range(40):
                a=math.tau*j/40;vs.append((cx+rx*math.cos(a),cy+ry*math.sin(a),z))
        fs.append(tuple(range(39,-1,-1)));fs.append(tuple(range(40,80)))
        for j in range(40):fs.append((j,(j+1)%40,(j+1)%40+40,j+40))
        def skinned(obj):
            obj.data.materials.append(leather)
            vg=obj.vertex_groups.new(name=bone);vg.add(list(range(len(obj.data.vertices))),1,'REPLACE')
            mod=obj.modifiers.new('Animation','ARMATURE');mod.object=rig;obj.parent=rig;meshes.append(obj)
            for p in obj.data.polygons:p.use_smooth=True
        me=bpy.data.meshes.new(name+'_Sandal');me.from_pydata(vs,[],fs);me.update()
        sole=bpy.data.objects.new(name+'_Sandal',me);bpy.context.collection.objects.link(sole);skinned(sole)
        for yy in [cy-ry*.25,cy+ry*.25]:
            cv=[];cf=[]
            for j in range(17):
                a=math.pi*j/16
                for off in [-.006,.006]:cv.append((cx+rx*.94*math.cos(a),yy+off,.008+.052*math.sin(a)))
            for j in range(16):cf.append((j*2,j*2+1,j*2+3,j*2+2))
            me=bpy.data.meshes.new('Strap');me.from_pydata(cv,[],cf);me.update()
            strap=bpy.data.objects.new(name+'_SandalStrap',me);bpy.context.collection.objects.link(strap);skinned(strap)
    bpy.ops.object.select_all(action='DESELECT');rig.select_set(True)
    for o in meshes:o.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.export_scene.fbx(filepath=str(OUT/f'SK_Ceremony{name}.fbx'),use_selection=True,add_leaf_bones=False,bake_anim=False,use_mesh_modifiers=False,axis_forward='-Z',axis_up='Y')
    print('CEREMONIAL CLOTHES',name,flush=True)
