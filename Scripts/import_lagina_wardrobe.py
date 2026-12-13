"""Refresh all six human meshes and clothing materials; run in Unreal Editor."""
import os, runpy
from pathlib import Path
import unreal
root=Path(unreal.Paths.project_dir())/'Scripts'
os.environ['LAGINA_PEOPLE_ONLY']='1'
os.environ['LAGINA_REFRESH_FABRIC']='1'
runpy.run_path(str(root/'import_lagina_population.py'),run_name='__main__')
os.environ.pop('LAGINA_HUMAN_PROFILE',None)
os.environ['THALEIA_REBUILD_MESH']='1'
runpy.run_path(str(root/'import_thaleia.py'),run_name='__main__')
unreal.log('LAGINA WARDROBE IMPORT COMPLETE')
