"""Convert reviewed, AI-assisted restoration designs into shallow relief geometry.

Run in the existing research environment (torch, transformers, scipy, pillow,
numpy). Atlas files are never modified. Crops isolate complete sculptural rows;
the resulting depth fields are artistic estimates, not measurements or scans.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
import torch
from transformers import AutoImageProcessor, AutoModelForDepthEstimation

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'ArtSource/LaginaRestoration'
# Reviewed row boundaries, in source pixels. Keep the full head-to-foot carving;
# exclude the horizontal separator mouldings from each next row.
ATLASES = [
    ('west', 'west-atlas.png', [(5,265),(282,532),(551,840),(860,1136),(1156,1396),(1415,1650)], ['IMG-058','IMG-059'], 'west-prompt.txt'),
    ('east', 'east-atlas.png', [(269,510),(530,777),(797,1043),(1062,1302),(1322,1558)], ['IMG-044','IMG-043'], 'east-prompt.txt'),
    ('north', 'north-1-atlas.png', [(5,304),(322,630),(650,941),(961,1247)], ['IMG-047','IMG-049'], 'north-1-prompt.txt'),
    ('north', 'north-2-atlas.png', [(5,311),(332,619),(639,919)], ['IMG-047','IMG-049'], 'north-2-prompt.txt'),
    ('south', 'south-1-atlas.png', [(5,364),(386,737),(763,1112),(1138,1498)], ['IMG-062','IMG-064'], 'south-1-prompt.txt'),
    ('south', 'south-2-atlas.png', [(415,808)], ['IMG-064'], 'south-2-final-prompt.txt'),
    ('south', 'south-3-atlas.png', [(5,338),(360,677),(703,1008)], ['IMG-064'], 'south-3-final-prompt.txt'),
]
SCENES = {
    'west': ['Opening divine duels','Shield goddess and giants','Hekate with torch, Poseidon and giant','Restored combatant and anguiped group','Bow and spear duels','Closing Gigantomachy'],
    'east': ['Rhea, nurse and infant','Shield-bearing Kouretes','Hekate carrying the wrapped stone','Kronos and messenger','Divine witnesses'],
    'north': ['Seated shield figure and attendants','Soldiers and Amazons at peace','Scribe and civic witnesses','Soldier and Amazon handclasp','Hekate and witnesses','Libation group','Seated and standing assembly'],
    'south': ['Seated god and offering figure','Seated goddesses and attendants','Lyre figure and tripod','Seated god and helmeted goddess','Libation and witnesses','Vessel bearers and seated god','Goddesses and attendants','Closing divine assembly'],
}


def main():
    prior = json.loads((ROOT/'ArtSource/LaginaResearch/relief-sources.json').read_text())
    model_info = prior['depth_model']
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    processor = AutoImageProcessor.from_pretrained(model_info['id'], revision=model_info['revision'], local_files_only=True)
    model = AutoModelForDepthEstimation.from_pretrained(model_info['id'], revision=model_info['revision'], local_files_only=True).to(device).eval()
    sources = {p['source']: p for p in prior['panels']}
    arrays, panels, atlases = {}, [], []
    counts = dict.fromkeys(SCENES, 0)
    for side, filename, bands, refs, prompt in ATLASES:
        file = DATA/filename
        photo = Image.open(file).convert('RGB')
        atlas_hash = hashlib.sha256(file.read_bytes()).hexdigest()
        atlases.append({'file':filename, 'sha256':atlas_hash, 'size':list(photo.size), 'prompt':prompt,
                       'references':[{'id':ref, 'url':sources[ref]['source_url'], 'credit':sources[ref]['credit']} for ref in refs]})
        for top, bottom in bands:
            assert 0 <= top < bottom <= photo.height
            counts[side] += 1
            asset = f'SM_FriezeRestored_{side.title()}_{counts[side]:02}'
            crop = photo.crop((2,top,photo.width-2,bottom))
            ratio = crop.width/crop.height
            rows, cols = 220, min(960, round(220*ratio))
            inputs = {k:v.to(device) for k,v in processor(images=crop,return_tensors='pt').items()}
            with torch.no_grad():
                inferred = model(**inputs).predicted_depth
            depth = torch.nn.functional.interpolate(inferred.unsqueeze(1),size=(rows,cols),mode='bicubic',align_corners=False)[0,0].cpu().numpy()
            lo, hi = np.percentile(depth,[8,99])
            depth = np.clip((depth-lo)/max(float(hi-lo),1e-6),0,1)
            depth = gaussian_filter(depth,.55)*.22
            # Small detail only. Broad shading is not interpreted as exact depth.
            grey = np.asarray(crop.resize((cols,rows)).convert('L'),dtype=np.float32)/255
            depth += np.clip(grey-gaussian_filter(grey,1.5),-.18,.18)*.018
            depth = np.clip(depth,.002,.225)
            y,x = np.mgrid[:rows,:cols]
            edge = np.minimum.reduce([x,cols-1-x,y,rows-1-y])
            depth *= np.clip(edge/3,0,1)
            assert np.isfinite(depth).all() and depth.max()>.1
            arrays[asset]=depth.astype(np.float32)
            panels.append({'asset':asset, 'side':side, 'width_m':round(ratio,6), 'height_m':1.0,
                           'atlas':filename, 'crop_px':[2,top,photo.width-2,bottom],
                           'scene':SCENES[side][counts[side]-1], 'status':'conjectural_restoration'})
            print(asset, depth.shape, 'aspect',round(ratio,3),flush=True)
    assert counts == {'west':6,'east':5,'north':7,'south':8}
    np.savez_compressed(DATA/'restoration-depths.npz',**arrays)
    metadata = {'version':1,'date':'2026-10-27','method':'AI-assisted complete scene hypotheses; locally inferred shallow mesh depth. Not scans, recovered originals, or statistically calibrated predictions.',
                'generation':'Built-in image_gen tool; exact selected prompts retained beside each source atlas.',
                'license':'CC BY-SA 4.0','depth_model':model_info,'atlases':atlases,'panels':panels}
    (DATA/'restoration-sources.json').write_text(json.dumps(metadata,indent=2)+'\n')
    placement = {'version':1,'mode':'conjectural_restoration','height_m':.86,'joint_m':.004,
                 'spans_m':{'east':17.78,'north':24.67,'west':17.78,'south':24.67},
                 'panels':[{k:p[k] for k in ('asset','side','width_m','height_m','scene','status')} for p in panels]}
    for side,span in placement['spans_m'].items():
        side_panels=[p for p in panels if p['side']==side]
        fit=(span-(len(side_panels)-1)*placement['joint_m'])/sum(p['width_m']*.86 for p in side_panels)
        assert .90 < fit < 1.08, (side,fit)
        print(side,'horizontal fit',round(fit,3),'span',span,flush=True)
    (ROOT/'Config/LaginaFriezeRestoration.json').write_text(json.dumps(placement,indent=2)+'\n')
    print('LAGINA RESTORATION DEPTHS COMPLETE',flush=True)


if __name__ == '__main__':
    main()
