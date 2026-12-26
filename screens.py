"""Live charts for the browser, kept separate from the simulation's trading inputs."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import math
import time
from urllib.parse import urlencode

from markets import now, request_data

INTERVALS = {'1m': 60, '5m': 300, '15m': 900, '1h': 3600, '4h': 14400}
MAX_COINS = 9
BARS = 96
TTL = 12_000


def candle(t, o, h, low, c, v):
    values = [float(i) for i in (o, h, low, c, v)]
    a, b, d, e, vol = values
    if not (all(math.isfinite(i) for i in values) and vol >= 0 and
            0 < d <= min(a, e) <= max(a, e) <= b):
        raise ValueError('Invalid chart prices')
    return [int(t)//1000, *values]


def history(key):
    coin, interval = key
    query = urlencode(dict(symbol=coin+'USDT', interval=interval, limit=BARS))
    rows = request_data('v1/klines?' + query)
    if not rows:
        raise ValueError('No chart history')
    return [candle(*r[:6]) for r in rows]


@dataclass
class Screen:
    seen: int
    rows: list = field(default_factory=list)
    stream_at: int = 0
    retry_at: int = 0
    received: int = 0
    failed: bool = False
    busy: bool = False

    def push(self, bar, stamp):
        if stamp < self.stream_at or (self.rows and bar[0] < self.rows[-1][0]):
            return
        self.stream_at = stamp
        if self.rows and bar[0] == self.rows[-1][0]:
            self.rows[-1] = bar
        else:
            self.rows.append(bar)
            self.rows = self.rows[-BARS:]

    def merge(self, rows, started, stamp):
        # Don't let an in-flight backfill overwrite a newer streaming bar.
        combined = {row[0]:row for row in rows}
        for r in self.rows:
            if r[0] > rows[-1][0] or (r[0] == rows[-1][0] and self.stream_at >= started):
                combined[r[0]] = r
        self.rows = sorted(combined.values())[-BARS:]
        self.received = stamp
        self.retry_at = stamp+8_000
        self.failed = False

    def due(self, stamp, interval):
        if self.busy or stamp < self.retry_at:
            return False
        if not self.received or not self.rows:
            return True
        # Reconcile finalized bars and repair gaps missed during disconnection.
        bucket = stamp//(INTERVALS[interval]*1000)
        return (stamp-self.stream_at>10_000 or stamp-self.received>180_000
                or self.received//(INTERVALS[interval]*1000) != bucket)


class Board:
    def __init__(self):
        self.charts = {}
        self.daily = {}
        self.last_seen = 0

    def directory(self, sim, stamp):
        self.last_seen = stamp
        result = []
        for c, (_, d) in sim.markets.items():
            price, ts = sim.quotes.get(c, (None, 0))
            volume = sim.trends.get(c, {}).get('volume',0)
            result.append([c, d, price, ts, round(volume)])
        return sorted(result, key=lambda r:(-r[-1],r[0]))

    def tickers(self, rows, mini):
        for r in rows:
            sym = r.get('s' if mini else 'symbol','')
            if not sym.endswith('USDT'):
                continue
            try:
                opened = float(r['o' if mini else 'openPrice'])
                ts = int(r['E' if mini else 'closeTime'])
            except (KeyError, ValueError, TypeError):
                continue
            if math.isfinite(opened) and opened > 0 and ts >= self.daily.get(sym[:-4], (0,0))[1]:
                self.daily[sym[:-4]] = (opened, ts)

    def subscriptions(self, stamp):
        return {coin.lower()+'usdt@kline_'+interval for (coin,interval),chart in self.charts.items()
                if stamp-chart.seen < TTL}

    def update(self, packet):
        k = packet['k']
        symbol = k['s']
        if not symbol.endswith('USDT'):
            return
        chart = self.charts.get((symbol[:-4],k['i']))
        if chart:
            chart.push(candle(*(k[i] for i in ('t','o','h','l','c','v'))), int(packet['E']))

    def panels(self, sim, coins, interval, stamp):
        if interval not in INTERVALS or len(coins)>MAX_COINS:
            raise ValueError('Unsupported layout or chart interval')
        result = {}
        self.last_seen = stamp
        for c in coins:
            if c not in sim.markets:
                continue
            tick, d = sim.markets[c]
            key = (c,interval)
            if key not in self.charts:
                if len(self.charts)>=36:
                    oldest=min(self.charts, key=lambda k:self.charts[k].seen)
                    del self.charts[oldest]
                self.charts[key] = Screen(stamp)
            chart = self.charts[key]
            chart.seen = stamp
            price, ts = sim.quotes.get(c, (None, 0))
            if chart.rows and chart.stream_at > ts and chart.rows[-1][0] <= chart.stream_at//1000:
                price, ts = chart.rows[-1][4], chart.stream_at
            opened, at = self.daily.get(c, (None, 0))
            change = (price/opened-1)*100 if opened and price and stamp-at<600_000 else None
            status = 'loading' if not chart.received else 'ok'
            if chart.failed or (chart.received and stamp-max(chart.received,chart.stream_at)>30_000):
                status = 'delayed'
            result[c] = dict(coin=c, d=d, tick=tick, price=price, time=ts, change=change,
                             bars=list(chart.rows), status=status, interval=interval)
        return result


def chart_worker(sim, lock):
    board = sim.board
    daily_at = 0
    jobs = {}
    with ThreadPoolExecutor(5) as pool:
        while True:
            stamp = now()
            for job in list(jobs):
                if not job.done():
                    continue
                key, chart, start = jobs.pop(job)
                try:
                    rows = job.result()
                    with lock:
                        if key:
                            chart.merge(rows, start, stamp)
                        else:
                            board.tickers(rows,False)
                except Exception as e:
                    print('Chart refresh',ascii(key),ascii(e), flush=True)
                    with lock:
                        if key:
                            chart.failed = True
                            chart.retry_at = stamp+10_000
                        else:
                            daily_at = stamp+60_000
                finally:
                    if key:
                        with lock:
                            chart.busy = False
            with lock:
                if stamp-board.last_seen<TTL and stamp>=daily_at:
                    jobs[pool.submit(request_data,'v1/ticker/24hr')] = (None,None,stamp)
                    daily_at=stamp+300_000
                for key, chart in sorted(list(board.charts.items()),key=lambda p:-p[1].seen):
                    if stamp-chart.seen>120_000:
                        del board.charts[key]
                    elif stamp-chart.seen<TTL and len(jobs)<6 and chart.due(stamp,key[1]):
                        chart.busy=True
                        jobs[pool.submit(history,key)]=(key,chart,stamp)
            time.sleep(.2)
