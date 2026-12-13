"""Refine the approved digital reliefs without regenerating their compositions.

Smooth subpixel noise, resolve the sampled contours on a finer surface, and
restore bounded fine carving from the existing design. This cannot recover
lost anatomy or archaeological measurements. The original depths are retained.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'ArtSource/LaginaRestoration'


def main():
    manifest=DATA/'restoration-sources.json'
    meta=json.loads(manifest.read_text())
    original=DATA/'restoration-depths.npz'
    out={}
    with np.load(original) as arrays:
        for panel in meta['panels']:
            raw=arrays[panel['asset']]
            # Keep edge-aware large forms. A capped sharpening term strengthens
            # shallow folds without extruding image shadows into large ridges.
            smooth=gaussian_filter(raw,.65)
            residual=np.clip(raw-smooth,-.0025,.0025)
            clean=smooth+residual
            target=zoom(clean,1.35,order=3)
            shape=np.clip(target-gaussian_filter(target,2.2),-.007,.007)
            photo=Image.open(DATA/panel['atlas']).convert('L').crop(panel['crop_px'])
            grey=np.asarray(photo.resize((target.shape[1],target.shape[0]),Image.Resampling.LANCZOS),dtype=np.float32)/255
            fine=grey-gaussian_filter(grey,1.3)
            figure=np.clip((target-.008)/.035,0,1)
            refined=target+.28*shape+np.clip(fine,-.15,.15)*.012*figure
            y,x=np.mgrid[:refined.shape[0],:refined.shape[1]]
            edge=np.minimum.reduce([x,refined.shape[1]-1-x,y,refined.shape[0]-1-y])
            refined=np.clip(refined,0,.23)*np.clip(edge/3,0,1)
            assert np.isfinite(refined).all()
            out[panel['asset']]=refined.astype(np.float32)
            print(panel['asset'],raw.shape,'->',refined.shape,flush=True)
    output=DATA/'restoration-depths-refined.npz'
    np.savez_compressed(output,**out)
    meta['refinement']={'archive':output.name,'base_sha256':hashlib.sha256(original.read_bytes()).hexdigest(),
                        'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),
                        'method':'Bounded multiscale carving refinement; 1.35x surface sampling. Same approved scenes. Not new archaeological evidence.',
                        'recipe':'Scripts/refine_lagina_reliefs.py',
                        'mesh_reduction':'Adaptive quadric decimation to 42% after 1.35x sampling, followed by four Unreal LODs; retains curvature while reducing flat backing geometry.'}
    manifest.write_text(json.dumps(meta,indent=2)+'\n')


if __name__=='__main__':main()
