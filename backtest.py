"""Replay Pulse's hourly signals with Binance historical candles. No paper account access."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import threading
import time
from urllib.parse import urlencode

import markets as m
from server import Simulator, fresh_account, FEE, INITIAL
from live import Scanner

H = m.HOUR


def utc(stamp):
    return datetime.fromtimestamp(stamp / 1000, timezone.utc).strftime('%Y-%m-%d %H:%M')


class Data:
    def __init__(self, folder):
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.next = 0

    def load(self, coin, end, count, interval='1h'):
        path = self.folder / f'{coin}-{interval}-{end}-{count}.gz'
        if path.exists():
            with gzip.open(path, 'rt') as stream:
                return json.load(stream)
        unit = H if interval == '1h' else 60000
        query = urlencode(dict(symbol=coin+'USDT', interval=interval,
                               startTime=end-count*unit, endTime=end-1, limit=count))
        for attempt in range(4):
            try:
                with self.lock:
                    time.sleep(max(0, self.next - time.monotonic()))
                    self.next = time.monotonic() + (0.185 if count >= 500 else 0.10)
                rows = m.request_data('v1/klines?' + query)
                if not isinstance(rows, list) or any(
                        not end-count*unit <= r[0] < end or r[6] != r[0]+unit-1 for r in rows):
                    raise ValueError(f'Invalid candles for {coin}')
                if rows:
                    tmp = path.with_suffix('.part')
                    with gzip.open(tmp, 'wt') as stream:
                        json.dump([r[:8] for r in rows], stream)
                    tmp.replace(path)
                return rows
            except (OSError, ValueError):
                if attempt == 3:
                    raise
                time.sleep(2**attempt)

    def download(self, end, days):
        directory = self.folder / f'markets-{end}.json'
        if not directory.exists():
            info = m.request_data('v1/exchangeInfo')
            coins = m.universe(info, m.now())
            listings = {s['baseAsset']: s['onboardDate'] for s in info['symbols']
                        if s['symbol'] == s['baseAsset']+'USDT'}
            directory.write_text(json.dumps({c: [*v, listings[c]] for c, v in coins.items()}))
        coins = json.loads(directory.read_text())
        offset, size = 0, 200 + days*24
        with ThreadPoolExecutor(7) as pool:
            while offset < size:
                count = min(920 if not offset else 960, size-offset)
                jobs = [pool.submit(self.load, c, end-offset*H, count)
                        for c, (_, _, listed) in coins.items() if listed < end-offset*H]
                for n, job in enumerate(as_completed(jobs), 1):
                    job.result()
                    if n % 100 == 0 or n == len(jobs):
                        print(f'Hours {offset+1}-{offset+count} | {n}/{len(jobs)} markets', flush=True)
                offset += count
        return coins


def prepare(data, coins, start, end):
    """Keep only completed bars in the indicator window. Never use entry-bar volume."""
    slots = {t: {} for t in range(start, end, H)}
    prices, missing = {}, 0
    for number, (coin, (_, _, listed)) in enumerate(coins.items(), 1):
        offset, size, rows = 0, (end-start)//H + 200, []
        while offset < size and listed < end-offset*H:
            n = min(920 if not offset else 960, size-offset)
            rows[:0] = data.load(coin, end-offset*H, n)
            offset += n
        if len({r[0] for r in rows}) != len(rows):
            raise ValueError(f'Duplicate candles for {coin}')
        candles = prices[coin] = {}
        for r in rows:
            r[1:5] = map(float, r[1:5])
            r[7] = float(r[7])
            if r[0] >= max(start, listed):
                candles[r[0]] = tuple(r[1:5])
        missing += max(0, (end-max(start, ((listed+H-1)//H)*H))//H) - len(candles)
        for i in range(m.MIN_BARS, len(rows)):
            t = rows[i][0]
            if t < start or t < listed + m.MIN_BARS*H or rows[i-m.MIN_BARS][0] < listed:
                continue
            if sum(r[7] for r in rows[i-24:i]) < m.VOLUME_FLOOR:
                continue
            window = rows[max(0, i-200):i]
            if window[0][0] < listed:
                window = [r for r in window if r[0] >= listed]
            if t-window[0][0] != len(window)*H:
                continue
            result = m.analyze(window, t)
            if not result['reason'] and result['score'] >= m.MIN_SCORE:
                slots[t][coin] = result
        if number % 100 == 0:
            print('Analyzed', number, 'markets', flush=True)
    print('Missing post-listing market hours', missing, flush=True)
    return slots, prices, missing


def candidates(slots, prices, coins):
    scanner = Scanner()
    for t, trends in slots.items():
        scanner.completed = scanner.listed = scanner.stream_time = t
        scanner.markets = {c: coins[c][:2] for c in trends}
        scanner.trends = trends
        for c in trends:
            entry = prices[c][t][0]
            scanner.quotes[c] = (entry, t)
            # Candle data has no bid/ask history. Bypass spread and freshness gates.
            scanner.books[c] = (entry, entry, t)
        for rank, signal in enumerate(scanner.signals(t), 1):
            signal['rank'] = rank
            yield signal


class Replay(Simulator):
    """Isolated fill ledger. No live worker, files or connections."""
    def friction(self, coin, stamp, stop=False):
        return 0  # Reports include fees only, so they stay comparable with the baseline.

    def __init__(self, signal):
        self.account = fresh_account()
        self.open_trade(signal, 1000, 'Replay', signal['hour'])
        self.p = self.account['positions'][0]
        del self.p['funded']
        self.p.update(minute_checks=0, ties=0)

    def targets(self, price, t):
        p = self.p
        while p['hits'] < 5 and (price-p['tp'][p['hits']])*p['side'] >= 0:
            self.fill(p, p['tp'][p['hits']], f"TP {p['hits']+1}", t)

    def bar(self, t, values, data=None):
        p = self.p
        op, hi, lo, _ = values
        side = p['side']
        best, worst = (hi, lo) if side == 1 else (lo, hi)
        if (op-p['stop'])*side <= 0:
            self.fill(p, op, 'Stop loss', t)
            return
        self.targets(op, t)
        if 'closed' in p:
            return
        stopped = (worst-p['stop'])*side <= 0
        hit = (best-p['tp'][p['hits']])*side >= 0
        if stopped and hit and data is not None:
            minutes = data.load(p['coin'], t+H, 60, '1m')
            if len(minutes) == 60 and all(r[0] == t+i*60000 for i,r in enumerate(minutes)):
                p['minute_checks'] += 1
                for row in minutes:
                    self.bar(row[0], tuple(map(float, row[1:5])))
                    if 'closed' in p:
                        return
                raise ValueError('Minute and hourly data disagree')
        if stopped:
            p['ties'] += int(hit)
            self.fill(p, p['stop'], 'Stop loss', t)
        elif hit:
            self.targets(best, t)


def replay(signals, prices, data, end):
    available, cash = 0, INITIAL
    records = []
    for s in signals:
        sim = Replay(s)
        p = sim.p
        p['auto'] = s['rank'] == 1 and s['hour'] >= available and cash >= 1000*(1+FEE)
        for t in range(s['hour'], end, H):
            bar = prices[s['coin']].get(t)
            if not bar:
                raise ValueError(f"Missing bars during {s['coin']} trade at {utc(t)}")
            sim.bar(t, bar, data)
            if 'closed' in p:
                break
        if 'closed' not in p:
            p['marked'] = p['pnl'] + (bar[3]-p['entry'])*p['side']*p['size']/p['entry']*(5-p['hits'])/5
        if p['auto']:
            available = (p['closed']//H+1)*H if 'closed' in p else end
            cash += p['pnl']
        records.append(p)
    return records


def calculate(folder, end, days):
    start = end-days*24*H
    data = Data(folder)
    coins = data.download(end, days)
    slots, prices, missing = prepare(data, coins, start, end)
    signals = list(candidates(slots, prices, coins))
    print('Checking exits for', len(signals), 'signals', flush=True)
    records = replay(signals, prices, data, end)
    result = dict(start=start, end=end, days=days, markets=len(coins), missing=missing,
                  fee=FEE, initial=INITIAL, records=records)
    for name, group in [('Auto', [p for p in records if p['auto']]),
                        ('First', [p for p in records if p['rank']==1]), ('All', records)]:
        done = [p for p in group if 'closed' in p]
        wins = sum(p['pnl']>0 for p in done)
        print(name, len(done), 'closed,', wins, 'wins,', len(group)-len(done), 'open,',
              round(sum(p['pnl'] for p in done), 2), 'net closed USDT')
    return result


def publish(result):
    root = Path(__file__).resolve().parent
    template = (root/'report-template.html').read_text(encoding='utf8')
    if template.count('__PULSE_DATA__') != 1:
        raise ValueError('Missing report template marker')
    payload = json.dumps(result, separators=(',', ':'), allow_nan=False).replace('<', r'\u003c')
    report = root/'backtest-report.html'
    tmp = report.with_suffix('.tmp')
    tmp.write_text(template.replace('__PULSE_DATA__', payload), encoding='utf8')
    tmp.replace(report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--days', type=int, default=90)
    parser.add_argument('--open', action='store_true', help='Open the standalone report')
    args = parser.parse_args()
    if not 1 <= args.days <= 365:
        parser.error('Choose between 1 and 365 days')
    end = m.now()//H*H
    cache = Path(__file__).resolve().parent/'.backtest-cache'
    print('Replaying', args.days, 'days through', utc(end), 'UTC')
    report = publish(calculate(cache, end, args.days))
    print('Saved', report)
    if args.open:
        import webbrowser
        webbrowser.open(report.as_uri())
