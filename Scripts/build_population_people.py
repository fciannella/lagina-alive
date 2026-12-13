"""Build five CC0-derived background visitor archetypes using the guide's animation pipeline.
Run with system Python; requires Blender, MPFB and the asset packs in Thaleia/sources.json.
"""
import json, os, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PROFILES=[
 dict(name='VisitorWoman',gender=0.,age=.55,muscle=.35,weight=.5,skin='middleage_caucasian_female',hair='braid01',garment='long_chiton',himation=True),
 dict(name='VisitorMan',gender=1.,age=.5,muscle=.55,weight=.48,skin='young_caucasian_male',hair='short01',short_tunic=True,garment='short_chiton',himation=False),
 dict(name='ElderMan',gender=1.,age=.85,muscle=.35,weight=.42,skin='old_caucasian_male',hair='short01',garment='long_chiton_himation',himation=True,beard='grey'),
 dict(name='RobedMan',gender=1.,age=.62,muscle=.55,weight=.58,skin='middleage_caucasian_male',hair='short01',garment='long_chiton_himation',himation=True,beard='brown'),
 dict(name='Attendant',gender=0.,age=.55,muscle=.4,weight=.5,skin='middleage_african_female',hair='afro01',garment='long_chiton',himation=False),
]
if __name__=='__main__':
 selected={s for s in os.environ.get('LAGINA_PEOPLE','').split(',') if s}
 for p in PROFILES:
  if selected and p['name'] not in selected:continue
  env=dict(os.environ,LAGINA_HUMAN_PROFILE=json.dumps(p),THALEIA_ASSETS=os.environ.get('THALEIA_ASSETS',str(ROOT/'ArtSource/Population/SourceAssets')))
  subprocess.run(['/Applications/Blender.app/Contents/MacOS/Blender','-b','--python-exit-code','1','--python',str(ROOT/'Scripts/build_thaleia.py')],env=env,check=True)
 (ROOT/'ArtSource/Population/profiles.json').write_text(json.dumps(PROFILES,indent=2)+'\n')
