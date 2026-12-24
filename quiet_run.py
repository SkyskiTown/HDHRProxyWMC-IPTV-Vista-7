"""Hide child consoles only in the managed background runtime."""
import os,pathlib,runpy,subprocess,sys
root=pathlib.Path(__file__).resolve().parent
target=pathlib.Path(sys.argv[1]).resolve()
if target not in [root/'main.py',root/'epg'/'auto_epg.py',root/'epg'/'update_epg.py',root/'epg'/'prepare_mce_v20.py']:
    raise SystemExit('Unsupported background script')
if os.name=='nt':
    original=subprocess.Popen
    class QuietPopen(original):
        def __init__(self,*args,**kwargs):
            kwargs['creationflags']=kwargs.get('creationflags',0)|subprocess.CREATE_NO_WINDOW
            info=kwargs.get('startupinfo') or subprocess.STARTUPINFO();info.dwFlags|=subprocess.STARTF_USESHOWWINDOW;info.wShowWindow=subprocess.SW_HIDE;kwargs['startupinfo']=info
            super().__init__(*args,**kwargs)
    subprocess.Popen=QuietPopen
os.environ['HDHR_BACKGROUND']='1';sys.argv=sys.argv[1:];sys.path.insert(0,str(target.parent));sys.path.insert(0,str(root));runpy.run_path(str(target),run_name='__main__')
