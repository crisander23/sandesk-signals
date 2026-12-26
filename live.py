"""Market data workers. Public streaming is independent of the browser session."""
import json
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlencode

from markets import HOUR, MAX_SPREAD, MIN_SCORE, QUOTE_AGE, WS, analyze, bars, levels, now, request_data, universe
from screens import Board

try:
    import websocket
except ImportError:
    websocket = None

CACHE = Path(__file__).with_name('.scan-cache.json')
VERSION = 1
LOCK = threading.RLock()

def report(part, error):
    print(part, str(error).encode('ascii','replace').decode(),flush=True)

class Scanner:
    def __init__(self):
        self.board = Board()
        self.markets = {}
        self.listed = 0
        self.trends = {}
        self.quotes = {}
        self.books = {}
        self.stream_time = self.rest_time = 0
        self.scanning = False
        self.completed = 0
        self.failures = 0
        self.error = ''

    def feed_type(self, stamp):
        if -2000 <= stamp-self.stream_time <= 4500:
            return 'stream'
        if -2000 <= stamp-self.rest_time <= 6500:
            return 'poll'
        return 'offline'

    def quote(self, coin, stamp):
        price, ts = self.quotes.get(coin,(None,0))
        if -2000 <= stamp-ts <= QUOTE_AGE:
            return price

    def ranked(self, stamp):
        hour = stamp//HOUR*HOUR
        counts = Counter()
        signals = []
        ready = (self.completed==hour and stamp-self.listed<900_000 and self.feed_type(stamp)!='offline')
        for coin,(tick,d) in self.markets.items():
            row=self.trends.get(coin)
            if not row or row['hour']!=hour:
                counts['pending']+=1
                continue
            if row['reason']:
                counts[row['reason']]+=1
                continue
            if row['score']<MIN_SCORE:
                counts['strength']+=1
                continue
            entry=self.quote(coin,stamp)
            bid,ask,ts=self.books.get(coin,(0,0,0))
            if not ready or not entry or not -2000<=stamp-ts<=20000 or not 0<bid<=ask:
                counts['stale']+=1
                continue
            if (ask-bid)/((bid+ask)/2)>MAX_SPREAD or abs(entry-(bid+ask)/2)>0.003*entry:
                counts['spread']+=1
                continue
            side,atr=row['side'],row['atr']
            extension=side*(entry-row['fast'])/atr
            if not 0<extension<=2:
                counts['extension']+=1
                continue
            prices=levels(entry,atr,side,tick,d)
            if not prices:
                counts['invalid']+=1
                continue
            tp,stop=prices
            signals.append(dict(coin=coin,d=d,side=side,hour=hour,entry=entry,tp=tp,stop=stop,
                                series=row['series'],time=self.quotes[coin][1],score=round(row['score'],4)))
        signals.sort(key=lambda s:(-s['score'],s['coin']))
        counts['passed']=len(signals)
        return signals[:3],dict(counts)

    def signals(self,stamp):
        return self.ranked(stamp)[0]

    def snapshot(self,stamp):
        signals,counts=self.ranked(stamp)
        total=len(self.markets)
        progress=total-counts.get('pending',0)
        feed=self.feed_type(stamp)
        msg=self.error
        if self.listed and stamp-self.listed>=900_000:
            msg='Waiting for a current Binance market list. New entries paused.'
        elif feed=='offline' and stamp-self.started>8000:
            msg='Live prices interrupted. Waiting for fresh Binance data.'
        elif self.books and stamp-max(v[2] for v in self.books.values())>20000:
            msg='Waiting for current spreads. New entries paused.'
        elif self.failures and not self.scanning:
            msg=f'Retrying {self.failures} incomplete markets. Automatic entries paused.'
        return dict(signals=signals, count=progress, total=total, filters=counts, stamp=stamp,
                    feed=max(self.stream_time,self.rest_time), mode=feed, error=msg,
                    loading=self.completed!=stamp//HOUR*HOUR or not total,
                    scanning=self.scanning, failed=self.failures, version=3)

def read_cache(hour):
    try:
        data=json.loads(CACHE.read_text(encoding='utf8'))
        if data['hour']==hour and data['version']==VERSION and isinstance(data['rows'],dict):
            return {c:t for c,t in data['rows'].items() if isinstance(t,dict)
                    and t.get('hour')==hour and 'reason' in t and
                    (t['reason'] or {'fast','atr','series','score','side'}<=t.keys())}
    except (OSError,ValueError,KeyError,TypeError):
        pass
    return {}

def write_cache(hour,rows):
    try:
        tmp=CACHE.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(version=VERSION,hour=hour,rows=rows),allow_nan=False),encoding='utf8')
        tmp.replace(CACHE)
    except (OSError,ValueError) as e:
        report('Scan cache',e)

def history(coin,hour):
    return analyze(bars(coin,hour),hour)

def scan_once(sim, pool):
    stamp=now()
    hour=stamp//HOUR*HOUR
    if not sim.markets or stamp-sim.listed>=300000 or sim.completed!=hour:
        directory=universe(request_data('v1/exchangeInfo'),stamp)
        with LOCK:
            sim.markets=directory
            sim.listed=now()
            sim.error=''
            sim.trends={c:t for c,t in sim.trends.items() if c in directory and t['hour']==hour}
    if not sim.trends:
        saved=read_cache(hour)
        with LOCK:
            sim.trends.update({c:t for c,t in saved.items() if c in sim.markets})
    missing=sim.markets.keys()-sim.trends.keys()
    if missing:
        with LOCK:
            sim.scanning=True
        jobs={pool.submit(history,c,hour):c for c in missing}
        for job in as_completed(jobs):
            try:
                row=job.result()
                with LOCK:
                    sim.trends[jobs[job]]=row
            except Exception as e:
                report('Hourly bars '+jobs[job],e)
        write_cache(hour,sim.trends)
    with LOCK:
        sim.failures=len(sim.markets.keys()-sim.trends.keys())
        sim.scanning=False
        sim.completed=hour

def scan(sim):
    with ThreadPoolExecutor(8) as pool:
        while True:
            try:
                scan_once(sim,pool)
                wait=45 if sim.failures else 300
            except Exception as e:
                report('Market list',e)
                with LOCK:
                    sim.scanning=False
                    sim.error='Binance market directory unavailable. Retrying…'
                wait=25
            time.sleep(min(wait,(HOUR-now()%HOUR)/1000+1))

def update_prices(sim,rows,stream,trade=False):
    stamp=now()
    updates={}
    for r in rows:
        sym=r['s' if stream else 'symbol']
        if not sym.endswith('USDT') or not sym[:-4].isalnum():
            continue
        ts=int(r['T' if trade else 'E'] if stream else r['time'])
        price=float(r['p' if trade else 'c'] if stream else r['price'])
        if 0<price<1e10 and -2000<=stamp-ts<=QUOTE_AGE:
            updates[sym[:-4]]=(price,ts)
    if not updates:
        return
    with LOCK:
        newest=max(t for _,t in updates.values())
        if stream:
            if not trade:
                sim.board.tickers(rows,True)
            sim.stream_time=max(newest,sim.stream_time)
        else:
            sim.rest_time=max(newest,sim.rest_time)
        for c,(price,ts) in updates.items():
            if ts>=sim.quotes.get(c,(0,0))[1]:
                sim.quotes[c]=(price,ts)
        sim.tick(stamp)

def stream(sim):
    if not websocket or not hasattr(websocket,'create_connection'):
        report('Streaming unavailable','Install websocket-client for live streaming. Using REST.')
        return
    retry=1
    while True:
        ws=None
        try:
            ws=websocket.create_connection(WS,timeout=7)
            watching=set()
            last_check=0
            while True:
                packet=json.loads(ws.recv())
                if isinstance(packet,list):
                    update_prices(sim,packet,True)
                    retry=1
                elif packet.get('e')=='aggTrade':
                    update_prices(sim,[packet],True,True)
                elif packet.get('e')=='kline':
                    with LOCK:
                        sim.board.update(packet)
                elif 'code' in packet:
                    report('Trade subscription',packet)
                # Follow traded prices for positions in addition to all-market snapshots.
                if time.monotonic()-last_check>=1:
                    last_check=time.monotonic()
                    with LOCK:
                        needed={p['coin'].lower()+'usdt@aggTrade' for p in sim.account['positions']}
                        needed.update(sim.board.subscriptions(now()))
                    for method,diff in [('SUBSCRIBE',needed-watching),('UNSUBSCRIBE',watching-needed)]:
                        if diff:
                            ws.send(json.dumps(dict(method=method,params=sorted(diff),id=now())))
                    watching=needed
        except Exception as e:
            report('Reconnecting market stream',e)
        finally:
            if ws:
                try:
                    ws.close(timeout=1)
                except Exception:
                    pass
        time.sleep(retry)
        retry=min(30,retry*2)

def poll(sim):
    """Seed all prices, reconcile periodically and bridge WebSocket outages."""
    last=0
    while True:
        streaming=sim.feed_type(now())=='stream'
        if time.monotonic()-last>=(60 if streaming else 3) or not last:
            try:
                update_prices(sim,request_data('v2/ticker/price'),False)
            except Exception as e:
                report('Price snapshot',e)
            last=time.monotonic()
        time.sleep(.5)

def spreads(sim):
    while True:
        try:
            data=request_data('v1/ticker/bookTicker')
            books={r['symbol'][:-4]:(float(r['bidPrice']),float(r['askPrice']),int(r['time']))
                   for r in data if r['symbol'].endswith('USDT')}
            with LOCK:
                sim.books=books
        except Exception as e:
            report('Bid and ask refresh',e)
        time.sleep(6)

def funding(sim):
    """Charge or credit settled funding on paper trades, including after downtime."""
    while True:
        with LOCK:
            due=sim.funding_due(now())
        for key,coin,start in due:
            try:
                stamp=now()
                rows=request_data('v1/fundingRate?'+urlencode(dict(
                    symbol=coin+'USDT',startTime=start+1,endTime=stamp,limit=1000)))
                with LOCK:
                    sim.settle(key,start,rows,stamp)
            except Exception as e:
                report('Funding '+coin,e)
            time.sleep(.7)
        time.sleep(30)
