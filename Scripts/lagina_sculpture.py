"""Editable carved ornament, in metres. Artistic profiles, not measured scans.

The gateway column follows Büyüközer 2015, pp. 75–77. The lion mask and
acanthus details are sculptural interpretations of documented architectural types.
"""
import math

PI = math.pi


def acanthus(mesh, angle, z, height, width, radius):
    # Deeply divided lobes, a convex central rib, and a recurved, overhanging
    # tip. A closed back gives each leaf thickness and an actual undercut.
    U, V = 24, 48

    def pos(u, t, back=0):
        envelope = math.sin(PI * max(.002, min(.998, t))) ** .65
        lobes = .70 + .30 * abs(math.cos(5 * PI * t)) ** .45
        fingers = 1 - .13 * abs(u) ** 3 * (1 + math.cos(22 * PI * t))
        tang = u * width * envelope * lobes * fingers
        # Prominent folded rib with incised secondary channels.
        vein = .014 * math.exp(-(u / .15) ** 2)
        groove = .009 * math.sin(PI * t) * math.cos(PI * (5*t - 1.7*abs(u))) ** 12
        radial = radius + .035 + .16*t + .20*t**7 + vein - .047*u*u - groove - back
        return (radial*math.cos(angle)-tang*math.sin(angle),
                radial*math.sin(angle)+tang*math.cos(angle),
                z + height*t - .145*t**9)

    verts = [pos(-1+2*i/U, j/V, back) for back in (0, .023)
             for j in range(V+1) for i in range(U+1)]
    n = (U+1)*(V+1)
    faces = []
    for j in range(V):
        for i in range(U):
            a = j*(U+1)+i; b = a+1; c = b+U+1; d = a+U+1
            faces.extend([(a,b,c,d),(a+n,d+n,c+n,b+n)])
    edge = (list(range(U+1)) + [j*(U+1)+U for j in range(1,V+1)] +
            [V*(U+1)+i for i in range(U-1,-1,-1)] + [j*(U+1) for j in range(V-1,0,-1)])
    for i,a in enumerate(edge):
        b = edge[(i+1)%len(edge)]; faces.append((a,a+n,b+n,b))
    mesh.add(verts,faces)


def south_column(Mesh):
    m = Mesh(); radius = .3575; height = 5.23; cap = .32
    profile = []
    # No torus or plinth: the published column stands directly on the stylobate.
    for j in range(121):
        t=j/120
        profile.append((radius*(1-.154*t+.018*math.sin(PI*t)),(height-cap)*t))
    m.lathe(profile, 240, 20, .023, flute_start=1.73/(height-cap))
    m.lathe([(.3025,4.91),(.306,4.94),(.323,4.97),(.329,4.99),
             (.337,5.01),(.350,5.04),(.382,5.10),(.408,5.13)],120)
    m.box((0,0,5.18),(.86,.86,.10))
    m.finish('SM_SouthGatewayColumn',.004)


def lion_spout(Mesh):
    """Build the approved lion reference as geometry, including a drain aperture."""
    import json
    import hashlib
    from pathlib import Path
    import numpy as np
    data=Path(__file__).resolve().parents[1]/'ArtSource/LaginaOrnament'
    meta=json.loads((data/'ornament-sources.json').read_text())
    assert hashlib.sha256((data/'lion-depth.npz').read_bytes()).hexdigest()==meta['depth_sha256']
    with np.load(data/'lion-depth.npz') as a:depth=a['depth']
    rows,cols=depth.shape; m=Mesh()
    vertices=[((x/(cols-1)-.5)*.38,(.5-y/(rows-1))*.40,float(depth[y,x]))
              for y in range(rows) for x in range(cols)]
    faces=[]
    # Keep the mane's whole silhouette. A rounded backing tucks into the sima;
    # the drain aperture is an actual opening through the relief, not pigment.
    for y in range(rows-1):
        for x in range(cols-1):
            px=((x+.5)/(cols-1)-.5)*.38; py=(.5-(y+.5)/(rows-1))*.40
            outer=(abs(px)/.185)**3.2+(abs(py)/.197)**3.2 < 1
            mouth=(px/.0115)**2+((py+.074)/.010)**2 < 1
            if outer and not mouth:
                a=y*cols+x;faces.append((a,a+cols,a+cols+1,a+1))
    # Compact the used points; this also prevents invisible unused border
    # vertices from changing the asset's bounding box and LOD computation.
    used=sorted({v for f in faces for v in f});mapping={v:i for i,v in enumerate(used)}
    vertices=[vertices[i] for i in used];faces=[tuple(mapping[v] for v in f) for f in faces]
    n=len(vertices); edges={}
    for f in faces:
        for a,b in zip(f,f[1:]+f[:1]):
            key=tuple(sorted((a,b)))
            if key in edges:del edges[key]
            else:edges[key]=(a,b)
    closed=faces+[tuple(n+v for v in reversed(f)) for f in faces]
    closed += [(a,b,b+n,a+n) for a,b in edges.values()]
    m.add(vertices+[(x,y,-.006) for x,y,z in vertices],closed)
    m.finish('SM_LionSpout')
