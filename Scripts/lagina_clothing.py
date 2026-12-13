"""Body-fitted, skinned tunics and light shoulder wraps.
The silhouette is interpretive; see ArtSource/Population/Costume-references.txt.
"""
import math, random
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree

def add_clothing(meshes,rig,profile,material):
    name=profile['name'];made=[]
    body=next(o for o in meshes if o.name==name)
    body.data.update()
    tree=KDTree(len(body.data.vertices))
    for v in body.data.vertices:tree.insert(v.co,v.index)
    tree.balance()
    surface=BVHTree.FromPolygons([v.co for v in body.data.vertices],[tuple(p.vertices) for p in body.data.polygons])
    groups={g.index:g.name for g in body.vertex_groups}
    linen=material('M_Thaleia_Linen',(.58,.51,.38),.92)
    mantle=material('M_Thaleia_Mantle',(.10,.19,.20) if profile.get('gender',0)<.5 else (.24,.075,.045),.94)
    leather=material('M_Thaleia_Leather',(.12,.075,.035),.86)
    bronze=material('M_Thaleia_Bronze',(.32,.19,.07),.4,.65)
    # Preview the same narrow sewn borders used by the native material.
    for mat in (linen,mantle):
        nodes=mat.node_tree.nodes;links=mat.node_tree.links;shader=nodes.get('Principled BSDF')
        tex=nodes.new('ShaderNodeTexCoord');split=nodes.new('ShaderNodeSeparateXYZ');links.new(tex.outputs['UV'],split.inputs[0])
        low=nodes.new('ShaderNodeMath');low.operation='LESS_THAN';low.inputs[1].default_value=.012;links.new(split.outputs['Y'],low.inputs[0])
        high=nodes.new('ShaderNodeMath');high.operation='GREATER_THAN';high.inputs[1].default_value=.988;links.new(split.outputs['Y'],high.inputs[0])
        edge=nodes.new('ShaderNodeMath');edge.operation='MAXIMUM';links.new(low.outputs[0],edge.inputs[0]);links.new(high.outputs[0],edge.inputs[1])
        mix=nodes.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(*mat.diffuse_color[:3],1);mix.inputs[2].default_value=(.035,.105,.10,1)
        links.new(edge.outputs[0],mix.inputs[0]);links.new(mix.outputs[0],shader.inputs['Base Color'])
        noise=nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=650
        bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.15;bump.inputs['Distance'].default_value=.0003
        links.new(tex.outputs['Object'],noise.inputs['Vector']);links.new(noise.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs['Normal'],shader.inputs['Normal'])
    female=profile.get('gender',0)<.5
    short=profile['garment']=='short_chiton'
    hem=.57 if short else (.12 if female else .20)
    # Cross-sections follow the actual fitted torso, whose centre moves forward
    # through the spine. An origin-centred cylinder produced the old inflated back.
    shape=[(hem,.29,.20,-.045),(.75,.235,.18,-.045),(.96,.205,.155,-.055),
           (1.02,.183,.155,-.075),(1.12,.195,.155,-.085),(1.25,.218,.16,-.075),
           (1.37,.218,.145,-.038),(1.46,.205,.095,.01)]
    def section(z):
        for a,b in zip(shape,shape[1:]):
            if z<=b[0]:
                t=max(0,min(1,(z-a[0])/(b[0]-a[0])))
                return tuple(a[i]+(b[i]-a[i])*t for i in (1,2,3))
        return shape[-1][1:]
    def weights(co):
        x,y,z=co
        leg=min(.88,max(0,(.97-z)/.55));left=.5+.5*math.tanh(x/.10)
        calf=min(.55,max(0,(.53-z)/.48))
        base={'pelvis':1-leg,'thigh_l':leg*left*(1-calf),'thigh_r':leg*(1-left)*(1-calf),
              'calf_l':leg*left*calf,'calf_r':leg*(1-left)*calf}
        if z<=.96:return base
        result={}
        for _,index,distance in tree.find_n(co,16):
            w=1/max(.015,distance)**2
            for g in body.data.vertices[index].groups:
                bone=groups[g.group]
                if bone in rig.data.bones:result[bone]=result.get(bone,0)+g.weight*w
        scale=sum(result.values());t=min(1,max(0,(z-.96)/.19));t=t*t*(3-2*t)
        result={n:w/scale*t for n,w in result.items()} if scale else {'spine_03':t}
        for n,w in base.items():result[n]=result.get(n,0)+w*(1-t)
        return result
    def mesh_object(label,verts,faces,mat,head=False,uv=None,cloth=False,skin_weights=None):
        data=bpy.data.meshes.new(label);data.from_pydata(verts,[],faces);data.update()
        o=bpy.data.objects.new(label,data);bpy.context.collection.objects.link(o);data.materials.append(mat)
        if uv:
            layer=data.uv_layers.new(name='GarmentUV')
            for p in data.polygons:
                us=[uv[data.loops[k].vertex_index][0] for k in p.loop_indices]
                wrap=max(us)-min(us)>.5
                for k in p.loop_indices:
                    u,v=uv[data.loops[k].vertex_index];layer.data[k].uv=(u+1 if wrap and u<.5 else u,v)
        for p in data.polygons:p.use_smooth=True
        if cloth:
            import bmesh
            bm=bmesh.new();bm.from_mesh(data);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00005);bm.to_mesh(data);bm.free()
            # A real edge thickness, baked before skinning/export. No paper-thin
            # doubled faces or disappearing reverse sides at the collar and hem.
            bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
            if len(data.vertices)>1000:
                soften=o.modifiers.new('Relax sewn panels','SMOOTH');soften.factor=.6;soften.iterations=4
                bpy.ops.object.modifier_apply(modifier=soften.name)
            shell=o.modifiers.new('Sewn thickness','SOLIDIFY');shell.thickness=.0018;shell.offset=0
            bpy.ops.object.modifier_apply(modifier=shell.name)
        for b in rig.data.bones:o.vertex_groups.new(name=b.name)
        for v in o.data.vertices:
            for bone,w in ({'head':1.} if head else (skin_weights or weights)(v.co)).items():
                if w>.00001:o.vertex_groups[bone].add([v.index],w,'REPLACE')
        o.parent=rig;o.matrix_parent_inverse=rig.matrix_world.inverted()
        mod=o.modifiers.new('Animation','ARMATURE');mod.object=rig
        made.append(o);return o
    def fit_front_back(x,y,z,clearance=.012):
        # Keep cloth above the skin in the rest pose, including the shoulder joins.
        cy=section(z)[2]
        if abs(y-cy)>1e-6:
            front=y<cy
            start=Vector((x,-1 if front else 1,z));direction=Vector((0,1 if front else -1,0))
            hit,_,_,_=surface.ray_cast(start,direction,2)
            if hit is not None:
                # A ray can hit an outstretched arm rather than the torso.
                # Limit the correction so adjacent cloth stays continuous.
                target=min(y,hit.y-clearance) if front else max(y,hit.y+clearance)
                y+=max(-.025,min(.025,target-y))
        if z>1.43 and abs(x)>.095:
            hit,_,_,_=surface.ray_cast(Vector((x,y,1.60)),Vector((0,0,-1)),.3)
            if hit is not None and hit.z<1.56:z+=max(0,min(.02,hit.z+clearance-z))
        return (x,y,z)
    segments=96;half=48;rings=65;verts=[];faces=[];uv=[]
    def fold(a,z):
        strength=.004+.008*max(0,min(1,(.98-z)/.8))
        return strength*(math.cos(a*13+.35*math.sin(z*3))+.3*math.cos(a*21+.8))
    def hole(z,top):
        return .28*math.sin(math.pi*max(0,min(1,(z-1.30)/(top-1.30)))) if z>1.30 else 0
    tops=[]
    for side in (0,1):
        offset=len(verts)
        for j in range(rings):
            t=j/(rings-1);opening=hole(hem+(1.465-hem)*t,1.465)
            for i in range(half+1):
                base=i*math.pi/half
                a=opening+(math.pi-2*opening)*i/half
                if side:a=-a
                top=1.465-.035*max(0,-math.sin(a))**4
                z=hem+(top-hem)*t;rx,ry,cy=section(z);f=fold(a,z)
                x=(rx+f)*math.cos(a);y=cy+(ry+f)*math.sin(a)
                verts.append(fit_front_back(x,y,z) if z>1.02 else (x,y,z))
                uv.append(((a%math.tau)/math.tau,t*.9))
                if j and i:
                    n=offset+j*(half+1)+i
                    face=(n-half-2,n-half-1,n,n-1)
                    faces.append(face if not side else tuple(reversed(face)))
        tops.append(offset+(rings-1)*(half+1))
        previous=tops[-1]
        for j in range(1,9):
            t=j/8;start=len(verts)
            for i in range(half+1):
                a=i*math.pi/half*(-1 if side else 1);outer=Vector(verts[tops[-1]+i])
                inner=Vector((.080*math.cos(a),.005+.073*math.sin(a),1.49-.067*max(0,-math.sin(a))**3))
                v=outer.lerp(inner,t);v.z+=.025*math.sin(math.pi*t)*abs(math.cos(a))
                verts.append(fit_front_back(*v,.010));uv.append(((a%math.tau)/math.tau,.9+.1*t))
                if i:
                    face=(previous+i-1,previous+i,start+i,start+i-1)
                    faces.append(face if not side else tuple(reversed(face)))
            previous=start
    tunic=mesh_object(name+'_Chiton',verts,faces,linen,uv=uv,cloth=True)
    # Soft woven belt follows the tunic surface; no thick projecting leather hoop.
    verts=[];faces=[]
    for j in range(4):
        z=.994+j*.004
        for i in range(segments):
            a=i*math.tau/segments;rx,ry,cy=section(z);f=fold(a,z)+.004
            verts.append(((rx+f)*math.cos(a),cy+(ry+f)*math.sin(a),z))
            if j:
                k=(i+1)%segments;faces.append(((j-1)*segments+i,(j-1)*segments+k,j*segments+k,j*segments+i))
    mesh_object(name+'_Girdle',verts,faces,leather,cloth=True)
    if profile.get('himation'):
        tunic_surface=BVHTree.FromPolygons([v.co for v in tunic.data.vertices],[tuple(p.vertices) for p in tunic.data.polygons])
        verts=[];faces=[];uv=[];rows=65
        for side in (0,1):
            offset=len(verts)
            for j in range(rows):
                t=j/(rows-1);opening=max(.025*max(0,(t-.97)/.03),hole(.607+(1.47-.607)*t,1.47))
                for i in range(half+1):
                    # Only the high shoulder has an armhole. Both cloth panels
                    # meet continuously below the arm and again over its top.
                    a=opening+(math.pi-opening)*i/half
                    if side:a=-a
                    top=1.16+.31*math.cos(a);bottom=.59+.045*math.sin(a+.4)
                    z=bottom+(top-bottom)*t;rx,ry,cy=section(z)
                    f=.010+.003*math.sin(a*9+.8*t)+.004*math.cos(t*math.pi*5+1.3*math.sin(a))*math.sin(math.pi*t)
                    x=(rx+f-.070*t**6*max(0,math.cos(a))**4)*math.cos(a);y=cy+(ry+f+.004)*math.sin(a)
                    co=Vector(fit_front_back(x,y,z,.026) if z>1.02 else (x,y,z))
                    center=Vector((0,cy,z));direction=(co-center).normalized()
                    hit,_,_,_=tunic_surface.ray_cast(center+direction*2,-direction,2)
                    if hit is not None and (co-center).length<(hit-center).length+.022:co=hit+direction*.022
                    verts.append(co);uv.append(((a%math.tau)/math.tau,t))
                    if j and i:
                        n=offset+j*(half+1)+i;face=(n-half-2,n-half-1,n,n-1)
                        faces.append(face if not side else tuple(reversed(face)))
        # Both fabric layers share local skin weights; independent nearest-skin
        # sampling makes the outer layer shear through the tunic during walking.
        cloth_tree=KDTree(len(tunic.data.vertices))
        for v in tunic.data.vertices:cloth_tree.insert(v.co,v.index)
        cloth_tree.balance()
        def mantle_weights(co):
            result={}
            for _,idx,d in cloth_tree.find_n(co,6):
                factor=1/max(.01,d)**2
                for g in tunic.data.vertices[idx].groups:
                    n=tunic.vertex_groups[g.group].name;result[n]=result.get(n,0)+g.weight*factor
            total=sum(result.values())
            return {n:w/total for n,w in result.items()}
        mesh_object(name+'_Himation',verts,faces,mantle,uv=uv,cloth=True,skin_weights=mantle_weights)
    # Discreet pinned joins rather than a coin floating on the chest.
    for x in [-.14,.14]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=6,radius=1,location=(x,-.01,1.50))
        o=bpy.context.object;o.name=name+'_ShoulderPin';o.scale=(.010,.012,.003)
        bpy.ops.object.transform_apply(location=True,rotation=True,scale=True);o.data.materials.append(bronze)
        o.vertex_groups.new(name='spine_05').add(list(range(len(o.data.vertices))),1,'REPLACE')
        o.parent=rig;o.matrix_parent_inverse=rig.matrix_world.inverted();mod=o.modifiers.new('Animation','ARMATURE');mod.object=rig;made.append(o)
    # Fit the beard to the actual jaw surface, with no floating beard primitive.
    if profile.get('beard'):
        body=next(o for o in meshes if o.name==name)
        tint=(.20,.18,.145) if profile['beard']=='grey' else (.075,.043,.022)
        beardmat=material('M_Thaleia_Beard',tint,.94)
        indices={};verts=[];faces=[]
        for poly in body.data.polygons:
            c=sum((body.data.vertices[i].co for i in poly.vertices),Vector())/len(poly.vertices)
            side=min(1,abs(c.x)/.075)
            top=1.599+.052*side**1.6
            if not (1.535<c.z<top and c.y<-.035 and abs(c.x)<.10):continue
            face=[]
            for idx in poly.vertices:
                if idx not in indices:
                    v=body.data.vertices[idx];co=v.co.copy();growth=.0035+.0018*math.sin(idx*12.37)
                    co+=v.normal*growth
                    if co.z<1.575:co.z-=.012*(1-(co.z-1.535)/.04)
                    indices[idx]=len(verts);verts.append(tuple(co))
                face.append(indices[idx])
            faces.append(tuple(face))
        assert len(faces)>20,'Beard must be fitted to a usable jaw surface'
        beard=mesh_object(name+'_Beard',verts,faces,beardmat,head=True)
        # Short curved strands break up the jaw silhouette and catch side light.
        rng=random.Random(271028);hairverts=[];hairfaces=[]
        for _ in range(900):
            face=rng.choice(beard.data.polygons);vv=[beard.data.vertices[i].co for i in face.vertices]
            origin=sum(vv,Vector())/len(vv);normal=face.normal.normalized()
            origin+=(vv[rng.randrange(len(vv))]-origin)*rng.random()*.85
            tangent=normal.cross(Vector((0,0,1))).normalized()
            if tangent.length<.1:tangent=Vector((1,0,0))
            length=rng.uniform(.004,.009);width=rng.uniform(.00025,.0006);first=len(hairverts)
            for k in range(3):
                t=k/2;center=origin+normal*(.001+length*.55*math.sin(math.pi*t/2))+Vector((0,0,-length*t))
                for side in [-1,1]:hairverts.append(tuple(center+tangent*side*width*(1-t*.8)))
                if k:hairfaces.append((first+(k-1)*2,first+(k-1)*2+1,first+k*2+1,first+k*2))
        mesh_object(name+'_BeardStrands',hairverts,hairfaces,beardmat,head=True)
    # Hidden body faces are removed only well inside the garment boundaries.
    # Skin along the neck/armholes remains intact; arm weighting follows the same
    # underlying body so these edges do not tear apart in the idle animation.
    bpy.ops.object.select_all(action='DESELECT');body.select_set(True);bpy.context.view_layer.objects.active=body
    bpy.context.tool_settings.mesh_select_mode=(False,False,True)
    for v in body.data.vertices:v.select=False
    for e in body.data.edges:e.select=False
    def covered(v):
        x,y,z=v.co
        # Spatial masks alone can remove a small patch of an elbow/upper arm
        # that crosses the torso bounds in the reference pose.
        if any(('arm' in groups[g.group] or 'hand' in groups[g.group]) and g.weight>.25 for g in v.groups):return False
        return hem+.012<z<1.40+.045*min(1,abs(x)/.14) and abs(x)<(.4 if z<.95 else (.24 if z<1.28 else .165))
    for p in body.data.polygons:p.select=all(covered(body.data.vertices[i]) for i in p.vertices)
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.delete(type='ONLY_FACE');bpy.ops.object.mode_set(mode='OBJECT')
    meshes.extend(made)
