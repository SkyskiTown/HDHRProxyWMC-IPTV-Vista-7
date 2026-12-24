"""Compatibility entry point for an explicit manual update; shares EPG lock."""
import pathlib, subprocess, sys
base=pathlib.Path(__file__).resolve().parent
sys.exit(subprocess.call([sys.executable, str(base/'auto_epg.py'), 'update'], cwd=str(base)))
