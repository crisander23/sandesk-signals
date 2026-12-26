import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from backtest import H, Replay, replay
import reports


def setup_signal(side=1, hour=H):
    return dict(coin='TEST', entry=100, side=side, hour=hour, rank=1, score=80,
                tp=[100 + side*n for n in (2, 3, 4, 5, 6)], stop=100 - side*2)


class ReplayTests(unittest.TestCase):
    def test_long_and_short_take_five_targets(self):
        for side in (1, -1):
            sim = Replay(setup_signal(side))
            sim.bar(H, (100, 107, 99, 104) if side == 1 else (100, 101, 93, 96))
            self.assertEqual(sim.p['hits'], 5)
            self.assertAlmostEqual(sim.p['pnl'], 40 - .5 - (1000 + side*40)*.0005)

    def test_partial_take_profit_can_still_lose(self):
        sim = Replay(setup_signal())
        sim.bar(H, (100, 102, 99, 101))
        self.assertNotIn('closed', sim.p)
        sim.bar(2*H, (97, 100, 96, 99))
        self.assertLess(sim.p['pnl'], 0)
        self.assertEqual([f['price'] for f in sim.p['fills']], [102, 97])

    def test_unresolved_tie_and_overlapping_entries(self):
        bars = {'TEST': {H: (100, 101, 99, 100), 2*H: (100, 107, 97, 100),
                         3*H: (100, 100, 99, 100)}}
        rows = replay([setup_signal(hour=h*H) for h in (1, 2, 3)], bars, None, 4*H)
        self.assertEqual([p['auto'] for p in rows], [True, False, True])
        self.assertEqual(rows[0]['reason'], 'Stop loss')
        self.assertEqual(rows[0]['ties'], 1)
        self.assertNotIn('closed', rows[2])


class ReportTests(unittest.TestCase):
    def test_fresh_checkout_baseline(self):
        with TemporaryDirectory() as tmp, patch.object(reports, 'LOCAL', Path(tmp)/'absent'):
            path, summary = reports.current_report()
            self.assertEqual(path, reports.BASELINE)
            self.assertEqual((summary['days'], summary['closed'], summary['wins']), (90, 104, 29))
            self.assertAlmostEqual(summary['net'], -509.84)

    def test_local_override_open_positions_and_fallback(self):
        with TemporaryDirectory() as tmp:
            local = Path(tmp)/'latest.html'
            with patch.object(reports, 'LOCAL', local):
                rows = [dict(auto=True, pnl=5), dict(auto=False, closed=1, pnl=7)]
                def write_report():
                    obj = dict(days=10, end=100*H, records=rows)
                    local.write_text(reports.MARKER + json.dumps(obj) + '</script>')
                write_report()
                self.assertEqual(reports.current_report()[1]['closed'], 0)
                rows.append(dict(auto=True, closed=2, pnl=3.25))
                write_report()
                summary = reports.current_report()[1]
                self.assertEqual((summary['closed'], summary['wins'], summary['net']), (1, 1, 3.25))
                local.write_text('incomplete')
                self.assertEqual(reports.current_report()[0], reports.BASELINE)
