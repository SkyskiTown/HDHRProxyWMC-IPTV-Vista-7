import pathlib,sys,time
from runtime_common import atomic,read,pid_live
root=pathlib.Path(__file__).resolve().parent
marker=read(root/'unified_runtime.json')
if not marker.get('token') or not pid_live(marker.get('pid')):
    print('No managed runtime found. If an old manual proxy is running, close it normally.');sys.exit(0)
print('Confirm MCE is closed and no recording is running or about to begin.')
if input('Type yes to stop: ').strip().lower()!='yes':sys.exit(1)
atomic(root/'unified_stop.json',{'token':marker['token']})
print('Stop requested. Waiting for EPG/recording-safe shutdown; no forced termination.')
for i in range(180):
    if not pid_live(marker['pid']):print('Managed runtime stopped.');sys.exit(0)
    time.sleep(2)
print('Stop is still pending. Do not force-end Python or EPG123. Check unified_runtime.log.');sys.exit(1)
