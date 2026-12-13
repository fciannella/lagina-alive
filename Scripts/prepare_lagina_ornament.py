"""Infer the approved lion design's sculptural depth, retaining full provenance."""
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
import torch
from transformers import AutoImageProcessor, AutoModelForDepthEstimation

ROOT=Path(__file__).resolve().parents[1];DATA=ROOT/'ArtSource/LaginaOrnament'
info=json.loads((ROOT/'ArtSource/LaginaResearch/relief-sources.json').read_text())['depth_model']
device='mps' if torch.backends.mps.is_available() else 'cpu'
processor=AutoImageProcessor.from_pretrained(info['id'],revision=info['revision'],local_files_only=True)
model=AutoModelForDepthEstimation.from_pretrained(info['id'],revision=info['revision'],local_files_only=True).to(device).eval()
photo=Image.open(DATA/'lion-design.png').convert('RGB');size=320
inputs={k:v.to(device) for k,v in processor(images=photo,return_tensors='pt').items()}
with torch.no_grad():raw=model(**inputs).predicted_depth
depth=torch.nn.functional.interpolate(raw.unsqueeze(1),size=(size,size),mode='bicubic',align_corners=False)[0,0].cpu().numpy()
lo,hi=np.percentile(depth,[5,99]);depth=np.clip((depth-lo)/(hi-lo),0,1)
grey=np.asarray(photo.resize((size,size)).convert('L'),dtype=np.float32)/255
depth=.012+.155*gaussian_filter(depth,.45)+np.clip(grey-gaussian_filter(grey,1.5),-.15,.15)*.012
np.savez_compressed(DATA/'lion-depth.npz',depth=depth.astype(np.float32))
meta={'asset':'SM_LionSpout','status':'Conjectural lion-head sima ornament. Motif documented; exact anatomy, projection, mane and drain opening are artistic.',
      'generation':'Built-in image_gen; no museum photograph used as input. Selected prompt: lion-prompt.txt',
      'design_sha256':hashlib.sha256((DATA/'lion-design.png').read_bytes()).hexdigest(),
      'depth_sha256':hashlib.sha256((DATA/'lion-depth.npz').read_bytes()).hexdigest(),
      'depth_model':info,'dimensions_m':[.38,.40,.167],
      'source_for_motif':'https://www.pau.edu.tr/lagina/tr/sayfa/hekate-tapinagi'}
(DATA/'ornament-sources.json').write_text(json.dumps(meta,indent=2)+'\n')
print('LAGINA LION DEPTH COMPLETE')
