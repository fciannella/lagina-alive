"""Mesh recipes for the catalogue reliefs and roof ornament.

Front faces point along local +Z, horizontal +X, vertical +Y. This matches the
existing coffer/anthemion convention. Derived figure meshes: CC BY-SA 4.0;
see ArtSource/LaginaResearch/relief-sources.json for individual credits.
"""
import json
import hashlib
import math
from pathlib import Path

import numpy as np


def build_panels(Mesh, data, metadata, archive):
    sources = json.loads((data / metadata).read_text())
    if 'refinement' in sources:
        info=sources['refinement']
        if hashlib.sha256((data/archive).read_bytes()).hexdigest()!=info['base_sha256']:
            raise ValueError('Re-run refine_lagina_reliefs.py after changing the source depths')
        archive=info['archive']
        if hashlib.sha256((data/archive).read_bytes()).hexdigest()!=info['sha256']:
            raise ValueError('Refined relief archive does not match its provenance record')
    with np.load(data / archive) as depths:
        for panel in sources['panels']:
            depth = depths[panel['asset']]
            h, w = depth.shape
            width = panel['width_m']
            m = Mesh()
            vertices = [((x/(w-1)-.5)*width, .5-y/(h-1), float(depth[y,x])) for y in range(h) for x in range(w)]
            faces = [(y*w+x, (y+1)*w+x, (y+1)*w+x+1, y*w+x+1) for y in range(h-1) for x in range(w-1)]
            m.add(vertices, faces)
            boundary = list(range(w)) + [y*w+w-1 for y in range(1,h)] + list(range(h*w-2,(h-1)*w-1,-1)) + [y*w for y in range(h-2,0,-1)]
            # Closed backing and bevel-free perimeter: no stretched photo edges.
            start = len(m.v)
            m.v.extend((vertices[i][0],vertices[i][1],-.045) for i in boundary)
            for j, a in enumerate(boundary):
                k = (j+1)%len(boundary)
                m.f.append((a,boundary[k],start+k,start+j));m.smooth.append(False)
            m.f.append(tuple(range(start,start+len(boundary))));m.smooth.append(False)
            m.finish(panel['asset'])


def build(Mesh, rosette):
    root = Path(__file__).resolve().parents[1]
    build_panels(Mesh, root/'ArtSource/LaginaResearch', 'relief-sources.json', 'relief-depths.npz')
    restoration = root/'ArtSource/LaginaRestoration'
    if (restoration/'restoration-sources.json').exists():
        build_panels(Mesh, restoration, 'restoration-sources.json', 'restoration-depths.npz')

    # Interpretive palmette antefix based on the published side elevation;
    # geometry is a new ornamental model, not a recovered archaeological object.
    m = Mesh()
    m.box((0,-.115,.015),(.29,.10,.055))
    for i in range(9):
        angle = math.radians(-78+i*19.5)
        length = .24 if i in (0,8) else .31-.014*abs(i-4)
        vertices=[]
        for j in range(19):
            t=j/18
            radius=.025+length*t
            half=.032*math.sin(math.pi*t)**.65
            for u in (-1,0,1):
                vertices.append((math.sin(angle)*radius+math.cos(angle)*u*half,
                                 -.10+math.cos(angle)*radius-math.sin(angle)*u*half,
                                 .025+.022*math.sin(math.pi*t)*(1-u*u)))
        faces=[(j*3+k,j*3+k+1,(j+1)*3+k+1,(j+1)*3+k) for j in range(18) for k in range(2)]
        m.add(vertices,faces)
        m.tube([(math.sin(angle)*(.03+length*t/20),-.10+math.cos(angle)*(.03+length*t/20),.045) for t in range(21)],.006,6,True)
    rosette(m,(0,-.09,.04),.045,7,.015)
    m.finish('SM_Antefix')

    from lagina_sculpture import lion_spout
    lion_spout(Mesh)
