from concurrent.futures import Future
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import live
import backtest
from markets import HOUR, MIN_SCORE, analyze
import server

NOW = 1000*HOUR + 60_000
START = NOW//HOUR*HOUR


def candles(count=200):
    rows = []
    for i in range(count):
        t, price = START-(count-i)*HOUR, 100+i*.2
        rows.append([t, price, price+.5, price-.5, price+.2, 0, t+HOUR-1, 5_000_000])
    return rows


class Pool:
    def submit(self, fn, *args):
        job = Future()
        try:
            job.set_result(fn(*args))
        except Exception as e:
            job.set_exception(e)
        return job


class LiveTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        for target, name, value in ((live, 'CACHE', self.folder/'cache.json'),
                                    (live, 'now', lambda: NOW), (server, 'now', lambda: NOW),
                                    (live, 'report', lambda *a: None), (server, 'report', lambda *a: None)):
            p = patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def simulator(self, broken=()):
        def bars(coin, hour):
            rows = candles()
            if coin in broken:
                del rows[broken[coin]]
            return rows
        sim = server.Simulator(self.folder/'account.json')
        markets = {c: (.01, 2) for c in ('GOOD', 'ODD')}
        with patch.object(live, 'universe', return_value=markets), \
                patch.object(live, 'request_data'), patch.object(live, 'bars', bars):
            live.scan_once(sim, Pool())
        price = candles()[-1][4]
        sim.rest_time = NOW
        sim.quotes = {c: (price, NOW) for c in markets}
        sim.books = {c: (price-.01, price+.01, NOW) for c in markets}
        return sim

    def request(self, sim):
        s = sim.signals(NOW)[0]
        return dict(action='open', size=100, **{k: s[k] for k in ('coin', 'hour', 'side', 'entry')})

    def blocked(self, sim):
        return patch.object(sim, 'file', self.folder/'missing'/'account.json')

    def test_old_gap_skips_only_that_coin(self):
        sim = self.simulator({'ODD': 100})
        self.assertEqual(sim.trends['ODD']['reason'], 'gap')
        self.assertEqual(sim.failures, 0)
        sim.action(dict(action='enable', size=1000), NOW)
        self.assertEqual([p['coin'] for p in sim.account['positions']], ['GOOD'])

    def test_score_cutoff_blocks_signals_and_auto_trade(self):
        self.assertEqual(MIN_SCORE, 70)
        sim = self.simulator()
        sim.trends['GOOD']['score'] = 70
        sim.trends['ODD']['score'] = 69.99
        signals, counts = sim.ranked(NOW)
        self.assertEqual([s['coin'] for s in signals], ['GOOD'])
        self.assertEqual(counts['strength'], 1)
        sim.trends['GOOD']['score'] = 69.99
        sim.action(dict(action='enable', size=1000), NOW)
        self.assertEqual(sim.account['positions'], [])

    def test_replay_uses_the_same_cutoff(self):
        rows = candles(202)
        class Data:
            def load(self, coin, end, count):
                return [list(r) for r in rows]
        result = analyze(rows[1:201], rows[201][0])
        for score, kept in ((69.99, 0), (70, 1)):
            with self.subTest(score=score), patch.object(
                    backtest.m, 'analyze', return_value={**result, 'reason': None, 'score': score}), patch('builtins.print'):
                slots, _, _ = backtest.prepare(Data(), {'GOOD': (.01, 2, 0)}, rows[201][0], START)
                self.assertEqual(sum(map(len, slots.values())), kept)

    def test_missing_latest_candle_still_retries(self):
        with self.assertRaises(ValueError):
            analyze(candles()[:-1], START)
        sim = self.simulator({'ODD': -1})
        self.assertEqual(sim.failures, 1)
        sim.action(dict(action='enable', size=1000), NOW)
        self.assertEqual(sim.account['positions'], [])

    def test_failed_save_rolls_back_and_recovers(self):
        sim = self.simulator()
        for req in (self.request(sim), dict(action='enable', size=1000)):
            with self.subTest(action=req['action']):
                with self.blocked(sim):
                    with self.assertRaises(OSError):
                        sim.action(req, NOW)
                    self.assertEqual(sim.account, server.fresh_account())
                    sim.tick(NOW)  # A price update must survive the outage.
                    self.assertTrue(sim.storage_error)
                sim.tick(NOW)
                self.assertFalse(sim.storage_error)
                self.assertEqual(json.loads(sim.file.read_text()), server.fresh_account())
        sim.action(self.request(sim), NOW)
        self.assertEqual(len(json.loads(sim.file.read_text())['positions']), 1)

    def test_failed_close_keeps_position_and_disable_holds(self):
        sim = self.simulator()
        sim.action(dict(action='enable', size=1000), NOW)
        held = json.dumps(sim.account)
        with self.blocked(sim):
            with self.assertRaises(OSError):
                sim.action(dict(action='close', id=sim.account['positions'][0]['id']), NOW)
            self.assertEqual(json.dumps(sim.account), held)
            with self.assertRaises(OSError):
                sim.action(dict(action='disable'), NOW)
        sim.tick(NOW)
        self.assertFalse(json.loads(sim.file.read_text())['auto'])

    def test_port_is_exclusive(self):
        # Address reuse on Windows would let the second bind succeed.
        self.assertEqual(bool(server.Server.allow_reuse_address), os.name != 'nt')
        first = server.Server((server.HOST, 0), server.Handler)
        self.addCleanup(first.server_close)
        with self.assertRaises(OSError):
            server.Server(first.server_address, server.Handler)


if __name__ == '__main__':
    unittest.main()
