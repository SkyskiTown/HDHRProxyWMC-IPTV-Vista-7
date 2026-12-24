"""Slot policy, state migration, no redownload on pending import, and failures."""
import datetime as dt
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch
from epg_schedule import action, slot, reserve_download, defer_download, MAX_DOWNLOAD_ATTEMPTS

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'epg'))
import auto_epg as a


class FourSlots(unittest.TestCase):
    def test_day_has_exactly_four_transitions(self):
        start=dt.datetime(2026,11,26)
        state={'enabled':True,'pending_import':False,'download_slot':slot(start)}
        seen=[]
        for minute in range(1440):
            now=start+dt.timedelta(minutes=minute)
            if action(state,now,True)=='tick':
                seen.append(now.strftime('%H:%M'))
                state['last_scheduled_slot']=slot(now)
                state['download_slot']=slot(now)
        self.assertEqual(seen,['00:15','06:15','12:15','18:15'])

    def test_restart_catches_latest_only_and_failure_waits(self):
        now=dt.datetime(2026,11,26,11,39)
        s={'enabled':True,'download_slot':'2026-11-25T18:15','pending_import':False}
        self.assertEqual(action(s,now,True),'tick')
        self.assertEqual(reserve_download(s,now),1)
        self.assertIsNone(action(s,now+dt.timedelta(minutes=9),True))
        self.assertEqual(action(s,now+dt.timedelta(minutes=10),True),'tick')
        self.assertEqual(reserve_download(s,now+dt.timedelta(minutes=10)),2)
        self.assertIsNone(action(s,now+dt.timedelta(minutes=29),True))
        self.assertEqual(action(s,now+dt.timedelta(minutes=30),True),'tick')
        self.assertEqual(reserve_download(s,now+dt.timedelta(minutes=30)),MAX_DOWNLOAD_ATTEMPTS)
        self.assertIsNone(action(s,now+dt.timedelta(minutes=35),True))
        self.assertEqual(action(s,now+dt.timedelta(hours=1),True),'tick')

    def test_success_cancels_retries_and_restart_preserves_count(self):
        import json
        now=dt.datetime(2026,11,26,6,15)
        s={'enabled':True,'pending_import':False}
        reserve_download(s,now);s=json.loads(json.dumps(s))
        self.assertEqual(action(s,now+dt.timedelta(minutes=10),True),'tick')
        self.assertEqual(reserve_download(s,now+dt.timedelta(minutes=10)),2)
        s['download_slot']=slot(now)
        self.assertIsNone(action(s,now+dt.timedelta(hours=1),True))

    def test_old_slot_retries_do_not_carry_forward(self):
        now=dt.datetime(2026,11,26,12,10)
        s={'enabled':True,'pending_import':False}
        reserve_download(s,now)
        new=now+dt.timedelta(minutes=5)
        self.assertEqual(action(s,new,True),'tick')
        self.assertEqual(reserve_download(s,new),1)

    def test_retry_delay_measured_from_failure(self):
        now=dt.datetime(2026,11,26,6,15)
        s={'enabled':True,'pending_import':False}
        reserve_download(s,now);defer_download(s,now+dt.timedelta(minutes=6))
        self.assertIsNone(action(s,now+dt.timedelta(minutes=15),True))
        self.assertEqual(action(s,now+dt.timedelta(minutes=16),True),'tick')

    def test_idle_or_inflight_never_spawns(self):
        now=dt.datetime(2026,11,26,12,45)
        for s in ({},{'enabled':True,'inflight':{'mxf':'test'}},{'enabled':True,'download_slot':slot(now),'pending_import':False}):
            self.assertIsNone(action(s,now,True))

    def test_pending_migration_and_error_gate(self):
        now=dt.datetime(2026,11,26,12,45)
        s={'enabled':True,'download_slot':slot(now)}
        self.assertEqual(action(s,now,True),'pending')
        s['pending_import']=False
        self.assertIsNone(action(s,now,True))
        s['pending_import']=True
        self.assertEqual(action(s,now,True),'pending')
        s['import_retry_after_slot']=slot(now)
        self.assertIsNone(action(s,now,True))
        self.assertEqual(action(s,now+dt.timedelta(hours=6),True),'tick')

    def run_mode(self,mode,state,refresh=None,importer=None,identity='line'):
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d);guide=base/'guide.xml';guide.touch()
            with patch.object(a,'BASE',base),patch.object(a,'STATE',base/'state.json'),patch.object(a,'LOG',base/'log'),patch.object(a,'GUIDE',guide),patch.object(a,'read_state',return_value=state),patch.object(a,'identity',return_value=identity),patch.object(sys,'argv',['auto_epg.py',mode]),patch.object(a,'refresh',side_effect=refresh) as ref,patch.object(a,'import_pending',side_effect=importer) as imp:
                rc=a.main();return rc,ref.call_count,imp.call_count

    def test_pending_never_downloads(self):
        s={'enabled':True,'approved_lineup':'line','pending_import':True}
        self.assertEqual(self.run_mode('pending',s),(0,0,1))

    def test_tick_records_attempt_before_download(self):
        s={'enabled':True,'approved_lineup':'line','pending_import':False}
        def failed(state):
            self.assertEqual(state['last_scheduled_slot'],slot(dt.datetime.now()))
            self.assertEqual(state['download_attempts'],1)
            raise RuntimeError('required source unavailable')
        self.assertEqual(self.run_mode('tick',s,refresh=failed),(0,1,0))
        self.assertEqual(self.run_mode('tick',s),(0,0,0))

    def test_unexpected_import_error_waits_next_slot(self):
        s={'enabled':True,'approved_lineup':'line','pending_import':True}
        self.assertEqual(self.run_mode('pending',s,importer=RuntimeError('broken')),(1,0,1))
        self.assertEqual(s['import_retry_after_slot'],slot(dt.datetime.now()))
        self.assertEqual(self.run_mode('pending',s),(0,0,0))

    def test_changed_lineup_does_not_download(self):
        s={'enabled':True,'approved_lineup':'line','pending_import':True}
        self.assertEqual(self.run_mode('tick',s,identity='different'),(0,0,0))
        self.assertEqual(s['last_scheduled_slot'],slot(dt.datetime.now()))

    def test_unchanged_guide_clears_pending(self):
        s={'enabled':True,'approved_lineup':'line','pending_import':True,'imported_input':'same'}
        with patch.object(a,'require_admin'),patch.object(a,'identity',return_value='line'),patch.object(a,'input_key',return_value='same'),patch.object(a,'save') as save,patch.object(a,'log'),patch.object(a,'run_worker') as worker:
            a.import_pending(s);self.assertFalse(s['pending_import']);save.assert_called_once();worker.assert_not_called()

    def test_busy_keeps_pending(self):
        s={'enabled':True,'approved_lineup':'line','pending_import':True}
        with patch.object(a,'require_admin'),patch.object(a,'identity',return_value='line'),patch.object(a,'input_key',return_value='new'),patch.object(a,'log'),patch.object(a.v21,'check_windows_processes',side_effect=RuntimeError('busy')),patch.object(a,'run_worker') as worker:
            a.import_pending(s);self.assertTrue(s['pending_import']);worker.assert_not_called()

if __name__=='__main__':unittest.main()
