import os, sys, runpy
from pathlib import Path
ROOT=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent
os.chdir(ROOT)
os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'browsers')
if len(sys.argv)>1 and sys.argv[1]=='--dinamica':
    os.environ['CARD_STUDIO_DINAMICA']='1'
runpy.run_path(str(ROOT/'server.py'),run_name='__main__')
