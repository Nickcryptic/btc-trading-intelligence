"""Regression checks for dashboard startup with an unavailable journal."""
import asyncio
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
import app


def asset_fixture(symbol):
    return {'direction':'LONG CANDIDATE','levels':{'entry':100,'stop':98,'tp1':102,'tp2':104,'tp3':106},
            'bias':60,'timing':70,'signal_candle_ts':1_800_000_000_000,
            '_observation_candles':[]}


class DashboardAvailability(unittest.TestCase):
    def setUp(self):
        self.original = app.STATE.copy()
        self.original_ready = app.JOURNAL_READY
        app.JOURNAL_READY=False
        app.STATE.update(journal_status='PENDING', assets={}, source_errors={}, signal_log={},
                         previous_direction={}, liquidity_history={}, liquidity_monitor={},
                         decision_log={}, observation_candles={})
        self.tmp=tempfile.TemporaryDirectory()

    def tearDown(self):
        app.STATE.clear()
        app.STATE.update(self.original)
        app.JOURNAL_READY=self.original_ready
        self.tmp.cleanup()

    def test_http_startup_and_market_data_with_unavailable_postgres(self):
        async def fetch_asset(client,symbol,macro):
            return asset_fixture(symbol)
        with patch.dict(os.environ,{'DATABASE_URL':'postgresql://test:test@127.0.0.1:1/test'},clear=True), \
                patch.object(app,'fetch_macro',AsyncMock(return_value={})), \
                patch.object(app,'fetch_asset',side_effect=fetch_asset), \
                patch.object(app,'refresh_etf',AsyncMock(return_value=None)), \
                patch.object(app,'liquidity_observation',return_value={}):
            with TestClient(app.app) as client:
                self.assertEqual(client.get('/').status_code,200)
                for _ in range(100):
                    state=client.get('/api/state').json()
                    if state['assets']:
                        break
                    time.sleep(.02)
                self.assertEqual(set(state['assets']),set(app.SYMBOLS))
                self.assertEqual(state['journal_status'],'UNAVAILABLE')
                self.assertTrue(all('not persisted' in state['source_errors'][symbol] for symbol in app.SYMBOLS))
                self.assertEqual(state['signal_log'],{symbol:[] for symbol in app.SYMBOLS})
                self.assertEqual(client.get('/api/health').json()['journal_status'],'UNAVAILABLE')
                self.assertEqual(client.get('/api/signals').status_code,503)

    def test_retry_after_database_recovers(self):
        async def exercise():
            with patch.object(app,'init_db',side_effect=RuntimeError('offline')):
                self.assertFalse(await app.ensure_journal_ready())
            with patch.dict(os.environ,{},clear=True), patch.object(app,'DB_PATH',Path(self.tmp.name)/'journal.db'):
                self.assertTrue(await app.ensure_journal_ready())
                self.assertEqual(app.STATE['journal_status'],'ONLINE')
                for n in range(6):
                    asset=asset_fixture('BTCUSDT')
                    asset['signal_candle_ts']+=n*900_000
                    rows=app.record_signal_log('BTCUSDT',asset,None,[])
                    with app.open_db() as db:
                        db.execute("UPDATE signals SET status='TP3 SEEN', coverage='COMPLETE' WHERE id=?",(rows[0]['id'],))
                self.assertEqual(len(rows),5)
                self.assertEqual(rows[0]['candle_ts'],1_800_004_500_000)
                self.assertEqual(rows[-1]['candle_ts'],1_800_000_900_000)
        asyncio.run(exercise())


if __name__=='__main__':
    unittest.main()
