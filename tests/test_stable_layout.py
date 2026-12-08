import json
import os
import tempfile
import unittest
from hdhr_proxy.m3u_parser import M3UChannel, build_lineup


def channel(n, url=None, group='test'):
    ch=M3UChannel(); ch.name=n; ch.tvg_id=n; ch.group_title=group
    ch.url=url or 'https://example.invalid/'+n
    return ch


def identities(rows):
    keys=('GuideNumber','ScannedCallSign','PhysicalChannel','Frequency','ProgramNumber','PMTPID','VideoPID','AudioPID')
    return {r['GuideName']:tuple(r[k] for k in keys) for r in rows}


class StableLayoutTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=os.path.join(self.tmp.name,'channel_layout.json')
    def build(self, channels, **kwargs):
        return build_lineup(channels,'http://127.0.0.1:5004',stable_layout_path=self.path,stable_device_id='104FFFFF',**kwargs)
    def test_initial_large_lineup_exactly_matches_upstream(self):
        cs=[channel('ch'+str(i)) for i in range(2539)]
        a,_=build_lineup(cs,'http://127.0.0.1:5004'); b,_=self.build(cs)
        self.assertEqual(a,b)
        c,_=self.build([channel('new')]+list(reversed(cs[1:])))
        x,y=identities(a),identities(c)
        self.assertEqual({k:v for k,v in x.items() if k!='ch0'},{k:v for k,v in y.items() if k!='new'})
        self.assertNotEqual(x['ch0'],y['new'])
        d,_=self.build(cs); self.assertEqual(identities(d),x)
    def test_url_update_and_restart(self):
        cs=[channel('one'),channel('two')]
        a,_=self.build(cs); b,m=self.build([channel('two','https://example.invalid/new?token=secret'),cs[0]])
        self.assertEqual(identities(a),identities(b)); self.assertIn('token=secret',m[a[1]['GuideNumber']].url)
        with open(self.path,encoding='utf8') as f: saved=f.read()
        self.assertNotIn('https:',saved); self.assertNotIn('secret',saved)
    def test_duplicate_identity_uses_stream_hash_not_order(self):
        a=channel('same','https://example.invalid/a'); b=channel('same','https://example.invalid/b')
        _,m=self.build([a,b]); _,n=self.build([b,a]); self.assertEqual({k:v.url for k,v in m.items()},{k:v.url for k,v in n.items()})
        _,q=self.build([channel('same','https://example.invalid/c'),b]); self.assertNotIn(a.url,[x.url for x in q.values()]); self.assertNotIn(next(k for k,v in m.items() if v.url==a.url),q)
    def test_no_renumber_on_bad_state(self):
        self.build([channel('one')]);
        with open(self.path,'w') as f: f.write('{invalid')
        with self.assertRaises(ValueError): self.build([channel('two')])
        with open(self.path) as f: self.assertEqual(f.read(),'{invalid')
    def test_no_renumber_on_empty_or_changed_plan(self):
        self.build([channel('one')]);
        with open(self.path,'rb') as f: before=f.read()
        with self.assertRaises(RuntimeError): self.build([])
        with self.assertRaises(RuntimeError): self.build([channel('one')],max_physical_channel=58)
        with open(self.path,'rb') as f: self.assertEqual(f.read(),before)
    def test_existing_mapping_preserved_new_collision_rejected(self):
        one=channel('one'); one.tvg_chno='100'
        self.build([one]); two=channel('two'); two.tvg_chno='100'
        with self.assertRaises(RuntimeError): self.build([one,two])
    def test_dvbt_unchanged(self):
        cs=[channel('one'),channel('two')]; a,_=build_lineup(cs,'http://127.0.0.1:5004',tuner_type='dvbt'); b,_=self.build(cs,tuner_type='dvbt'); self.assertEqual(a,b); self.assertFalse(os.path.exists(self.path))
