"""Infer shallow relief geometry from licensed, unmodified museum photographs.

Offline after the model and catalogue photographs have been cached. This is a
single-view artistic depth estimate, NOT a scan. No source textures are exported.
Use a separate environment with torch, transformers, pillow, scipy and numpy.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
import torch
from transformers import AutoImageProcessor, AutoModelForDepthEstimation
from transformers.utils.hub import cached_file

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'ArtSource/LaginaResearch'
MODEL = 'depth-anything/Depth-Anything-V2-Small-hf'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=ROOT.parent / 'Research/LaginaCatalogue')
    args = parser.parse_args()
    sources = json.loads((DATA / 'relief-sources.json').read_text())
    catalogue = {p['id']: p for p in json.loads((DATA / 'catalogue-manifest.json').read_text())['entries']}
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    revision = sources.get('depth_model', {}).get('revision')
    processor = AutoImageProcessor.from_pretrained(MODEL, revision=revision)
    model = AutoModelForDepthEstimation.from_pretrained(MODEL, revision=revision).to(device).eval()
    arrays, placements = {}, []
    for panel in sources['panels']:
        filename = args.cache / (panel['source'] + '.jpg')
        photo = Image.open(filename).convert('RGB')
        left, top, right, bottom = panel['crop']
        crop = photo.crop((round(left*photo.width), round(top*photo.height), round(right*photo.width), round(bottom*photo.height)))
        ratio = crop.width / crop.height
        rows, cols = 220, max(120, min(640, round(220*ratio)))
        inputs = {k: v.to(device) for k, v in processor(images=crop, return_tensors='pt').items()}
        with torch.no_grad():
            result = model(**inputs).predicted_depth
        depth = torch.nn.functional.interpolate(result.unsqueeze(1), size=(rows, cols), mode='bicubic', align_corners=False)[0, 0].cpu().numpy()
        # Relative inverse-depth: near surfaces project out of the backing.
        # Robust limits suppress isolated museum background estimates.
        lo, hi = np.percentile(depth, [4, 98])
        depth = np.clip((depth-lo)/max(float(hi-lo), 1e-6), 0, 1)
        depth = gaussian_filter(depth, .65) * panel['depth_m']
        # Tiny surface detail only; illumination is not treated as measured depth.
        grey = np.asarray(crop.resize((cols, rows)).convert('L'), dtype=float)/255
        detail = np.clip(grey-gaussian_filter(grey, 2), -.2, .2)*.009
        depth = np.maximum(.002, depth+detail)
        # Blend perimeter into a dressed backing instead of extruding photo borders.
        y, x = np.mgrid[:rows, :cols]
        edge = np.minimum.reduce([x, cols-1-x, y, rows-1-y])
        depth *= np.clip(edge/4, 0, 1)
        assert np.isfinite(depth).all()
        arrays[panel['asset']] = depth.astype(np.float32)
        entry = catalogue[panel['source']]
        panel['source_sha256'] = hashlib.sha256(filename.read_bytes()).hexdigest()
        panel['width_m'] = round(ratio, 5)
        panel['height_m'] = 1.0
        panel['license'] = entry['verified_metadata']['LicenseShortName']['value']
        panel['credit'] = entry['catalogue_credit']
        panel['source_url'] = entry['source']
        placements.append({k:panel[k] for k in ('asset','side','width_m','height_m')})
        print(panel['asset'], depth.shape, 'width', round(ratio, 2), flush=True)
    np.savez_compressed(DATA / 'relief-depths.npz', **arrays)
    resolved_revision = Path(cached_file(MODEL, 'config.json', revision=revision)).parent.name
    sources['depth_model'] = {'id': MODEL, 'revision': resolved_revision, 'license': 'Apache-2.0', 'device': device}
    (DATA / 'relief-sources.json').write_text(json.dumps(sources, indent=2)+'\n')
    (ROOT / 'Config/LaginaFriezes.json').write_text(json.dumps({'panels':placements}, indent=2)+'\n')
    print('LAGINA RELIEF DEPTHS COMPLETE', flush=True)


if __name__ == '__main__':
    main()
