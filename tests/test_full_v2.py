import datetime as dt,json,os,pathlib,sys,tempfile,time,unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'epg'))
import download_sources as d,auto_epg as a,unified_runtime as r
from runtime_common import atomic,marker_live
from hdhr_proxy.m3u_parser import M3UChannel,build_lineup
class FullV2(unittest.TestCase):
    def test_real_workers_and_deadline(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td); worker=p/'worker.py'
            worker.write_text("import sys,time,pathlib\ncode=sys.argv[2];d=pathlib.Path(sys.argv[3])\nif code=='slow':time.sleep(20)\nelif code=='bad':print('HTTP 403 Forbidden');sys.exit(1)\n(d/('epg_'+code+'.xml')).write_text('<tv/>')\n")
            t=time.monotonic();errors=d.fetch_all(['CN'],['slow','bad','good'],p,p/'health.json',worker,max_workers=3,total_seconds=10,source_seconds=2.5,primary_seconds=5)
            self.assertLess(time.monotonic()-t,10.5);self.assertIn('slow',errors);self.assertIn('bad',errors);self.assertTrue((p/'epg_good.xml').is_file());self.assertFalse((p/'epg_slow.xml').exists());health=d.load_health(p/'health.json');self.assertGreater(health['bad']['retry_after']-time.time(),21000)
            errors=d.fetch_all(['CN'],['bad','slow'],p,p/'health.json',worker,max_workers=3,total_seconds=6,source_seconds=2.5,primary_seconds=5);self.assertTrue(errors['bad'].startswith('cooldown'))
    def test_required_failure_retains_guide(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td);(p/'guide.xml').write_text('old');worker=p/'worker.py';worker.write_text('raise SystemExit(1)')
            with self.assertRaises(RuntimeError):d.fetch_all(['CN'],[],p,p/'health.json',worker,total_seconds=2)
            self.assertEqual((p/'guide.xml').read_text(),'old')
    def test_failure_backoff(self):
        x=d.failure_health({},'HTTP 403',100);self.assertEqual(x['retry_after'],21700);self.assertEqual(d.failure_health(x,'HTTP 403',100)['retry_after'],86500);self.assertEqual(d.failure_health({},'timeout',100)['retry_after'],1900)
    def test_marker_identity(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td);atomic(p/'unified_ready.json',{'pid':os.getpid(),'token':'test'});self.assertTrue(marker_live(p,'test'));self.assertFalse(marker_live(p,'old'))
    def test_automatic_no_download_without_proxy(self):
        with tempfile.TemporaryDirectory() as td,patch.object(a,'BASE',pathlib.Path(td)),patch.object(a,'LOG',pathlib.Path(td)/'log'),patch.object(sys,'argv',['auto_epg.py','tick']),patch.object(a,'read_state',return_value={'enabled':True,'approved_lineup':'line'}),patch.object(a,'identity',side_effect=a.Deferred('offline')),patch.object(a,'refresh') as ref,patch.object(a,'import_pending') as imp:
            self.assertEqual(a.main(),0);ref.assert_not_called();imp.assert_not_called()
    def test_no_download_if_lineup_changed(self):
        with tempfile.TemporaryDirectory() as td,patch.object(a,'BASE',pathlib.Path(td)),patch.object(a,'LOG',pathlib.Path(td)/'log'),patch.object(sys,'argv',['auto_epg.py','tick']),patch.object(a,'read_state',return_value={'enabled':True,'approved_lineup':'line'}),patch.object(a,'save'),patch.object(a,'identity',return_value='other'),patch.object(a,'refresh') as ref:
            self.assertEqual(a.main(),0);ref.assert_not_called()
    def test_stable_layout(self):
        with tempfile.TemporaryDirectory() as td:
            def ch(n):
                c=M3UChannel();c.name=n;c.url='https://example.invalid/'+n;c.tvg_id=n;return c
            path=str(pathlib.Path(td)/'layout.json');cs=[ch('one'),ch('two'),ch('three')];x,_=build_lineup(cs,'http://127.0.0.1:5004',stable_layout_path=path,stable_device_id='104ABCDA');y,_=build_lineup(cs[::-1],'http://127.0.0.1:5004',stable_layout_path=path,stable_device_id='104ABCDA');self.assertEqual(x,y)
    def test_real_http_readiness(self):
        import threading
        from http.server import BaseHTTPRequestHandler,HTTPServer
        dev={'DeviceID':'104ABCDA','TunerCount':2};row={'GuideNumber':'2.1','GuideName':'CCTV1','ScannedCallSign':'H1401','VirtualMajor':2,'VirtualMinor':1,'PhysicalChannel':14,'ProgramNumber':1,'Frequency':473000000};data={'/discover.json':dev,'/lineup.json':[row]}
        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                b=json.dumps(data[self.path]).encode();self.send_response(200);self.end_headers();self.wfile.write(b)
            def log_message(self,*args):pass
        server=HTTPServer(('127.0.0.1',0),H);th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
        try:
            cfg={'http_port':server.server_port,'device_id':'104ABCDA','tuner_count':2};self.assertTrue(r.readiness(cfg));self.assertIsNone(r.readiness(dict(cfg,device_id='104AAAAA')));data['/lineup.json']=[];self.assertIsNone(r.readiness(cfg));data['/lineup.json']=[row,row];self.assertIsNone(r.readiness(cfg))
        finally:server.shutdown();server.server_close();th.join()
if __name__=='__main__':unittest.main()
