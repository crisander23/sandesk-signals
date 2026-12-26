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

    def test_entry_and_exit_costs(self):
        sim = self.simulator()
        sim.action(self.request(sim), NOW)
        p = sim.account['positions'][0]
        half = .01/p['entry']
        self.assertAlmostEqual(p['costs'], 100*(half+server.SLIP))
        self.assertAlmostEqual(p['pnl'], -100*(server.FEE+half+server.SLIP))
        entry_cost, cash = p['costs'], sim.account['cash']
        self.assertAlmostEqual(cash, server.INITIAL+p['pnl'])
        sim.fill(p, p['stop'], 'Stop loss', NOW)
        value = 100*p['stop']/p['entry']
        self.assertAlmostEqual(p['costs']-entry_cost, value*(half+server.STOP_SLIP))
        self.assertAlmostEqual(sim.account['cash'], server.INITIAL+p['pnl'])
        self.assertAlmostEqual(p['pnl'], value-100-p['fees']-p['costs'])
        sim.books = {}
        self.assertAlmostEqual(sim.friction('GOOD', NOW), .0005+server.SLIP)

    def test_replay_has_no_added_costs(self):
        sim = backtest.Replay(dict(coin='X', entry=100, side=1, hour=HOUR, rank=1, score=80,
                                   tp=[102, 103, 104, 105, 106], stop=98))
        sim.fill(sim.p, 98, 'Stop loss', 2*HOUR)
        self.assertAlmostEqual(sim.p['pnl'], -20-.5-.49)
        self.assertFalse({'costs', 'funding', 'funded'} & sim.p.keys())

    def test_funding_sign_partial_size_and_late_settlement(self):
        def row(t, rate, mark='100'):
            return dict(fundingTime=t, fundingRate=str(rate), markPrice=mark)
        for side in (1, -1):
            with self.subTest(side=side):
                sim = server.Simulator(self.folder/f'fund{side}.json')
                sim.open_trade(dict(coin='X', entry=100, side=side, hour=START,
                                    tp=[100+side*n for n in (2, 3, 4, 5, 6)], stop=100-side*2), 1000, 'Auto', START+60_000)
                p = sim.account['positions'][0]
                self.assertEqual(sim.funding_due(START+HOUR-1), [])
                before, t1, t2 = p['pnl'], START+HOUR, START+2*HOUR
                due = sim.funding_due(t1+5000)
                self.assertEqual(due, [(p['id'], 'X', START+60_000)])
                # Not published yet: keep asking. Then charge once, even if applied twice.
                sim.settle(p['id'], p['funded'], [], t1+5000)
                self.assertTrue(sim.funding_due(t1+30_000))
                start = p['funded']
                for _ in range(2):
                    sim.settle(p['id'], start, [row(t1, .001)], t1+30_000)
                self.assertAlmostEqual(p['funding'], side*1.0)
                self.assertAlmostEqual(p['pnl'], before-side*1.0)
                self.assertEqual(sim.funding_due(t1+HOUR//2), [])
                # One target filled, then closed just after the next settlement.
                sim.fill(p, p['tp'][0], 'TP 1', t1+60_000)
                sim.fill(p, 100, 'Manual close', t2+10_000)
                self.assertEqual(sim.account['positions'], [])
                self.assertTrue(sim.funding_due(t2+20_000))
                sim.settle(p['id'], p['funded'], [row(t2, .001, ''), row(t2+HOUR, .001)], t2+HOUR+5000)
                self.assertAlmostEqual(p['funding'], side*1.8)
                self.assertAlmostEqual(sim.account['cash'], server.INITIAL+p['pnl'])
                self.assertEqual(sim.funding_due(t2+9*HOUR), [])

    def test_existing_open_trade_upgrades(self):
        old = server.fresh_account()
        old['positions'] = [dict(coin='X', d=2, side=-1, hour=START, entry=100, tp=[98, 97, 96, 95, 94], stop=102,
                                 size=1000, source='Auto', hits=0, opened=START+5, id='old', pnl=-.5, fills=[], fees=.5)]
        old['history'] = [dict(old['positions'][0], id='past', closed=START+3*HOUR, reason='Stop loss')]
        path = self.folder/'old.json'
        path.write_text(json.dumps(old))
        sim = server.Simulator(path)
        self.assertEqual(sim.funding_due(START+HOUR), [('old', 'X', START+5)])
        sim.fill(sim.account['positions'][0], 102, 'Stop loss', START+HOUR)
        self.assertGreater(sim.account['history'][0]['costs'], 0)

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
