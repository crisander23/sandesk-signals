"""Public Binance data and filters. No API key or order endpoint is used."""
import json
import math
import threading
import time
from decimal import Decimal
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

HOUR = 3_600_000
VOLUME_FLOOR = 10_000_000
MAX_SPREAD = 0.001
QUOTE_AGE = 15_000
MIN_BARS = 100
MIN_SCORE = 70  # Shared by the live scanner and the replay.
REST = 'https://fapi.binance.com/fapi/'
WS = 'wss://fstream.binance.com/market/ws/!miniTicker@arr'
_gate = threading.Lock()
_cooldown = _next_bar = 0.0

def now():
    return time.time_ns() // 1_000_000

def request_data(path):
    """Pace history reads independently of live quotes, share backoff on rate limits."""
    global _cooldown, _next_bar
    bars = path.startswith('v1/klines')
    while True:
        with _gate:
            t = time.monotonic()
            delay = max(_cooldown, _next_bar if bars else 0) - t
            if delay <= 0:
                if bars:
                    _next_bar = t + 0.09
                break
        time.sleep(delay)
    try:
        with urlopen(REST + path, timeout=7) as res:
            weight = int(res.headers.get('x-mbx-used-weight-1m',0))
            if weight >= 2000:
                with _gate:
                    _next_bar = max(_next_bar, time.monotonic()+61-time.time()%60)
            return json.load(res)
    except HTTPError as e:
        if e.code in (418,429):
            with _gate:
                retry = e.headers.get('Retry-After','')
                wait = int(retry) if retry.isdigit() else (180 if e.code==418 else 65)
                _cooldown = max(_cooldown, time.monotonic()+max(wait,5))
        raise

def universe(data, stamp):
    targets = {}
    for s in data['symbols']:
        c = s['baseAsset']
        if (s['status']!='TRADING' or s['contractType']!='PERPETUAL'
            or s.get('underlyingType')!='COIN' or s['quoteAsset']!='USDT'
            or not c.isalnum() or s['symbol']!=c+'USDT'
            or not s['onboardDate'] <= stamp < s['deliveryDate']):
            continue
        tick = Decimal(next(f['tickSize'] for f in s['filters'] if f['filterType']=='PRICE_FILTER'))
        if tick > 0:
            targets[c] = (float(tick), max(0,-tick.normalize().as_tuple().exponent))
    if not targets:
        raise ValueError('Empty exchange directory')
    return targets

def smooth(seq, n, alpha):
    avg = sum(seq[:n]) / n
    for v in seq[n:]:
        avg += (v - avg) * alpha
    return avg

def ema(seq,n):
    return smooth(seq,n,2/(n+1))

def analyze(rows, hour):
    rows = [r for r in rows if r[6] < hour]
    if len(rows) < MIN_BARS:
        return dict(hour=hour, reason='young')
    if rows[-1][6] != hour-1:
        raise ValueError('Latest closed candle not available yet')
    # A hole in older history will not fill on retry. Skip the coin, as the replay does.
    if any(b[0]-a[0]!=HOUR for a,b in zip(rows,rows[1:])):
        return dict(hour=hour, reason='gap')
    closes = [float(r[4]) for r in rows]
    spans = [max(float(r[2]),prev) - min(float(r[3]),prev)
             for r,prev in zip(rows[1:],closes)]
    volumes = [float(r[7]) for r in rows[-24:]]
    atr = smooth(spans,14,1/14)
    if not all(math.isfinite(v) and v>0 for v in [atr]+closes) or not all(
            math.isfinite(v) and v>=0 for v in volumes):
        return dict(hour=hour, reason='invalid')
    # Take the closing hour of each complete UTC 4h bar. Ignore the forming bar.
    four = [p for r,p in zip(rows,closes) if (r[6]+1)%(4*HOUR)==0]
    fast, slow = ema(closes,20), ema(closes,50)
    side = 1 if closes[-1]>fast>slow else -1 if closes[-1]<fast<slow else 0
    volume = sum(volumes)
    gap = abs(fast-slow)/atr
    path = sum(abs(x-y) for x,y in zip(closes[-13:-1],closes[-12:]))
    efficiency = side*(closes[-1]-closes[-13])/path if path else 0
    aligned = (side*(ema(four,8)-ema(four,21))>0 and side*(fast-ema(closes[:-3],20))>0)
    # Ranking components are capped to keep a single spike from dominating.
    relative = 8*sum(volumes[-3:])/volume if volume else 0
    score = (40*min(gap/2.5,1)+30*max(0,efficiency)+15*min(relative/2,1)
             +15*min(math.log10(1+volume/VOLUME_FLOOR)/2,1))
    reason = ('volume' if volume<VOLUME_FLOOR else
              'trend' if not aligned or gap<0.5 or efficiency<=0 else
              'range' if not 0.0025<=atr/closes[-1]<=0.05 else None)
    return dict(hour=hour,reason=reason,side=side,score=score,atr=atr,fast=fast,
                series=closes[-36:],volume=volume,gap=gap,efficiency=efficiency,relative=relative)

def bars(coin,hour):
    params=urlencode(dict(symbol=coin+'USDT',interval='1h',endTime=hour-1,limit=200))
    return request_data('v1/klines?'+params)

def levels(entry,atr,side,tick,d):
    step = 1.5*atr*side
    def snap(mult):
        return round(round((entry+step*mult)/tick)*tick,d)
    tp=[snap(n) for n in (1,1.5,2,2.5,3)]
    stop=snap(-1)
    if min(tp+[stop])<=0 or len(set(tp+[stop,entry]))!=7 or (stop-entry)*side>=0 or (tp[0]-entry)*side<=0:
        return None
    return tp,stop
