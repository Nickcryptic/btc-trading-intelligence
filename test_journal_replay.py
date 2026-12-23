import asyncio,datetime,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,AsyncMock
import app
from test_dashboard_availability import asset_fixture

class JournalRegression(unittest.TestCase):
    def setUp(self):
        self.issued=datetime.datetime(2026,12,10,5,16,30,tzinfo=datetime.timezone.utc)
        self.first=app.issuance_cursor({'ts':self.issued.isoformat()})
        self.row={'ts':self.issued.isoformat(),'symbol':'BTCUSDT','side':'SHORT','entry':100.,'stop':102.,'tp1':98.,'tp2':96.,'tp3':94.,'status':'SL SEEN','coverage':'GAP','checked_until_ms':self.first+86400000,'observed_at':'2026-12-22T22:24:00+00:00'}
    def bar(self,i,lo,hi):
        return {'ts':self.first+i*60000,'open':100.,'close':100.,'low':lo,'high':hi,'volume':10.}
    def test_gap_does_not_create_terminal(self):
        r=app.reconcile_signal(self.row,[self.bar(1000,99,104)])
        self.assertEqual(r['status'],'UNVERIFIED HISTORY')
        self.assertIsNone(r['observed_at'])
        self.assertEqual(r['checked_until_ms'],self.first)
    def test_full_replay_can_correct_old_false_terminal(self):
        r=app.reconcile_signal(self.row,[self.bar(0,99,101),self.bar(1,93,99),self.bar(2,99,103)])
        self.assertEqual(r['status'],'TP3 SEEN')
        self.assertTrue(app.verified_terminal(r))
    def test_missing_intermediate_minute_cannot_create_sl(self):
        r=app.reconcile_signal(self.row,[self.bar(0,99,101),self.bar(2,99,104)])
        self.assertEqual(r['status'],'UNVERIFIED HISTORY')
    def test_historical_backfill_reaches_target_before_later_stop(self):
        async def check():
            with patch.object(app,'historical_candles',AsyncMock(return_value=[self.bar(0,99,101),self.bar(1,93,99)])) as fetch:
                result=await app.replay_journal_rows('BTCUSDT',[self.row],[self.bar(10000,99,104)],'Kraken Futures perpetual')
                self.assertEqual(result[0]['status'],'TP3 SEEN')
                self.assertEqual(fetch.await_count,1)
        asyncio.run(check())
    def test_open_signal_blocks_overlapping_same_or_opposite_side(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{},clear=True), patch.object(app,'DB_PATH',Path(tmp)/'journal.db'):
            app.init_db()
            a=asset_fixture('BTCUSDT')
            rows=app.record_signal_log('BTCUSDT',a,None,[])
            self.assertEqual(len(rows),1)
            b=asset_fixture('BTCUSDT');b['signal_candle_ts']+=900000
            rows2=app.record_signal_log('BTCUSDT',b,None,[])
            self.assertEqual(len(rows2),1)
            self.assertEqual(b['journal_entry_state'],'HOLD LONG')
            c=asset_fixture('BTCUSDT');c['signal_candle_ts']+=1800000;c['direction']='SHORT CANDIDATE'
            rows3=app.record_signal_log('BTCUSDT',c,None,[])
            self.assertEqual(len(rows3),1)
            with app.open_db() as db:db.execute("UPDATE signals SET status='TP3 SEEN', coverage='COMPLETE'")
            rows4=app.record_signal_log('BTCUSDT',b,None,[])
            self.assertEqual(len(rows4),2)
if __name__=='__main__':unittest.main()
