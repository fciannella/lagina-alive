"""Create small, tileable weave maps shared by all native character materials."""
from pathlib import Path
import numpy as np
from PIL import Image
out=Path(__file__).resolve().parents[1]/'ArtSource/Population/Fabric'
out.mkdir(exist_ok=True)
size=512
y,x=np.mgrid[:size,:size]/16
warp=.5+.5*np.cos(x*np.pi*2)
weft=.5+.5*np.cos(y*np.pi*2)
over=(np.floor(x)+np.floor(y))%2
height=(warp*(1-over)+weft*over)*.7+(warp+weft)*.15
# Periodic slubs vary thread brightness without repeating obvious large marks.
slub=.003*np.sin(x*np.pi/4)+.002*np.sin(y*np.pi/8)
shade=np.clip(.94+.015*height+slub,0,1)
Image.fromarray(np.uint8(shade*255)).convert('RGB').save(out/'T_LaginaFabricColor.png')
dx=(np.roll(height,-1,1)-np.roll(height,1,1))*.10
dy=(np.roll(height,-1,0)-np.roll(height,1,0))*.10
normal=np.stack([-dx,dy,np.ones_like(dx)],axis=-1)
normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
Image.fromarray(np.uint8((normal*.5+.5)*255)).save(out/'T_LaginaFabricNormal.png')
print('Wrote shared woven-fabric maps',out)
