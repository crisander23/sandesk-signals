"""Resolve the local replay or the bundled baseline and summarize closed auto trades."""
from functools import lru_cache
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASELINE = ROOT / 'reports' / 'baseline.html'
LOCAL = ROOT / 'backtest-report.html'
MARKER = '<script id="data" type="application/json">'


@lru_cache(maxsize=2)
def _summary(path, modified_ns, size):
    # The last two parameters invalidate the cache after an atomic report replacement.
    payload = path.read_text(encoding='utf8').partition(MARKER)[2].partition('</script>')[0]
    data = json.loads(payload)
    trades = [p for p in data['records'] if p['auto'] and p.get('closed')]
    wins = sum(p['pnl'] > 0 for p in trades)
    pnl = sum(p['pnl'] for p in trades)
    days, end = int(data['days']), int(data['end'])
    if not math.isfinite(pnl) or not 1 <= days <= 365 or not 0 < end < 8640000000000000:
        raise ValueError('Invalid backtest values')
    return dict(days=days, end=end, closed=len(trades), wins=wins, net=round(pnl, 2),
                baseline=path == BASELINE)


def current_report():
    for path in (LOCAL, BASELINE):
        try:
            stat = path.stat()
            return path, _summary(path, stat.st_mtime_ns, stat.st_size)
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            continue
    return None, None
