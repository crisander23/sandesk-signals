"""Pulse local USDT perpetual paper simulator. Reads public prices only."""
import json
import os
import sys
import threading
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from markets import HOUR, MAX_SPREAD, now
from live import Scanner, LOCK, report, scan, poll, stream, spreads, funding
from screens import chart_worker
from reports import current_report

ROOT = Path(__file__).resolve().parent
FILE = ROOT / "paper-account.json"
HOST = "127.0.0.1"
PORT = 8765
URL = f"http://{HOST}:{PORT}"
FEE = 0.0005
# Assumed slippage beyond half the live spread, as a share of the filled value.
SLIP = 0.0003
STOP_SLIP = 0.0010
# Binance can publish a funding settlement a little late. Keep checking this long.
FUNDING_LAG = 600_000
INITIAL = 10000

def fresh_account():
    return dict(cash=INITIAL, auto=False, size=1000, lastAuto=0, positions=[], history=[])

class Simulator(Scanner):
    def __init__(self, file):
        super().__init__()
        self.file = file
        self.account = json.loads(file.read_text()) if file.exists() else fresh_account()
        self.started = now()
        self.saved = json.dumps(self.account)
        for p in self.account['positions']:
            p.setdefault('funded', p['opened'])
        self.storage_error = False

    def save(self):
        data = json.dumps(self.account, allow_nan=False)
        if self.saved != data or self.storage_error:
            temp = self.file.with_suffix('.tmp')
            try:
                temp.write_text(data)
                temp.replace(self.file)
                self.saved = data
                self.storage_error = False
            except OSError:
                self.storage_error = True
                raise

    def available(self):
        a = self.account
        return a['cash'] - sum(p['size'] * (5-p['hits'])/5 for p in a['positions'])

    def friction(self, coin, stamp, stop=False):
        """Half the live spread plus assumed slippage. Falls back to the widest entry spread."""
        bid, ask, ts = self.books.get(coin,(0,0,0))
        fresh = -2000 <= stamp-ts <= 20000 and 0 < bid <= ask
        half = (ask-bid)/(ask+bid) if fresh else MAX_SPREAD/2
        return min(half,.01) + (STOP_SLIP if stop else SLIP)

    def charge(self, p, cost):
        if cost:
            p['costs'] = p.get('costs',0) + cost

    def open_trade(self, s, size, source, stamp):
        if type(size) not in (int,float) or not 10 <= size <= INITIAL:
            raise ValueError('Choose a size between 10 and 10,000 USDT.')
        if any(p['coin']==s['coin'] for p in self.account['positions']):
            raise ValueError('There is already a trade open for this coin.')
        cost = size*self.friction(s['coin'],stamp)
        fee = size*FEE
        if self.available() < size+fee+cost:
            raise ValueError('Insufficient free paper balance including costs.')
        p = {k:v for k,v in s.items() if k not in ('series','time')}
        p.update(size=size, source=source, hits=0, opened=stamp, id=f"{stamp}-{s['coin']}",
                 pnl=-fee-cost, fills=[], fees=fee, funded=stamp)
        self.charge(p,cost)
        self.account['positions'].insert(0,p)
        self.account['cash'] -= fee+cost

    def fill(self,p,price,reason,stamp):
        units = p['size']/p['entry'] * (1 if reason.startswith('TP') else 5-p['hits'])/5
        fee = units*price*FEE
        cost = units*price*self.friction(p['coin'],stamp,reason=='Stop loss')
        profit = units*(price-p['entry'])*p['side'] - fee - cost
        self.charge(p,cost)
        p['fees'] += fee
        p['pnl'] += profit
        self.account['cash'] += profit
        p['fills'].append(dict(price=price, reason=reason, time=stamp, pnl=profit))
        if reason.startswith('TP'):
            p['hits'] += 1
            if p['hits'] < 5:
                return
        p.update(closed=stamp, reason=reason)
        self.account['positions'].remove(p)
        self.account['history'].insert(0,p)

    def funding_due(self,stamp):
        """Trades held through an hour mark whose funding is not settled yet."""
        a = self.account
        return [(p['id'],p['coin'],p['funded']) for p in a['positions']+a['history']
                if 'funded' in p and min(stamp,p.get('closed',stamp))//HOUR*HOUR > p['funded']]

    def settle(self,key,start,rows,stamp):
        """Apply Binance funding published after start. A closed trade can still owe its last one."""
        a = self.account
        p = next((p for p in a['positions']+a['history'] if p['id']==key),None)
        if not p or p['funded'] != start:
            return
        paid, done = 0, start if len(rows)>=1000 else max(start,stamp-FUNDING_LAG)
        for r in rows:
            t = int(r['fundingTime'])
            done = max(done,t)
            if start < t <= p.get('closed',stamp):
                left = 5 - sum(f['reason'].startswith('TP') and f['time']<t for f in p['fills'])
                price = float(r.get('markPrice') or 0) or p['entry']
                paid += float(r['fundingRate'])*p['side']*p['size']/p['entry']*left/5*price
        p['funded'] = done
        p['funding'] = p.get('funding',0) + paid
        p['pnl'] -= paid
        a['cash'] -= paid

    def tick(self,stamp):
        a = self.account
        for p in list(a['positions']):
            price = self.quote(p['coin'],stamp)
            if not price:
                continue
            if (price-p['stop'])*p['side'] <= 0:
                self.fill(p,price,'Stop loss',stamp)
            else:
                while p['hits'] < 5 and (price-p['tp'][p['hits']])*p['side'] >= 0:
                    self.fill(p,p['tp'][p['hits']],f"TP {p['hits']+1}",stamp)
        if a['auto'] and not self.scanning and not self.failures and not self.storage_error and a['lastAuto'] < stamp//HOUR*HOUR and not any(
                p['source']=='Auto' for p in a['positions']):
            for s in self.signals(stamp):
                try:
                    self.open_trade(s,a['size'],'Auto',stamp)
                except ValueError:
                    continue
                a['lastAuto'] = s['hour']
                break
        try:
            failing = self.storage_error
            self.save()
        except OSError as e:
            # Keep prices and exits running. The next tick retries the write.
            if not failing:
                report('Account file',e)

    def action(self,req,stamp):
        before = json.dumps(self.account)
        try:
            self.apply(req,stamp)
        except OSError:
            # A change reported as failed must not appear later. Turning auto-trade off still holds.
            if req.get('action') != 'disable':
                self.account = json.loads(before)
            raise

    def apply(self,req,stamp):
        action = req.get('action')
        a = self.account
        if self.storage_error and action != 'disable':
            raise ValueError('Account file unavailable. Check write access.')
        if action == 'open':
            s = next((s for s in self.signals(stamp) if s['coin']==req.get('coin')),None)
            if not s or req.get('hour') != s['hour'] or req.get('side') != s['side']:
                raise ValueError('Signal expired. Check the current signals.')
            if type(req.get('entry')) not in (int,float) or not abs(s['entry']-req['entry'])<=abs(s['stop']-s['entry'])*.1:
                raise ValueError('Price moved. Reopen the trade ticket to review the new levels.')
            self.open_trade(s,req.get('size'),'Manual',stamp)
        elif action=='close':
            p = next((p for p in a['positions'] if p['id']==req.get('id')),None)
            if not p:
                raise ValueError('This trade is already closed.')
            price = self.quote(p['coin'],stamp)
            if not price:
                raise ValueError('Waiting for a fresh price.')
            self.fill(p,price,'Manual close',stamp)
        elif action=='enable':
            size = req.get('size')
            if type(size) not in (int,float) or not 10 <= size <= INITIAL or size*(1+FEE+MAX_SPREAD/2+SLIP)>self.available():
                raise ValueError('Choose at least 10 USDT within the free balance including costs.')
            a.update(auto=True,size=size)
            self.tick(stamp)
        elif action=='disable':
            a['auto']=False
        else:
            raise ValueError('Unknown paper action.')
        self.save()

    def state(self,stamp):
        a=self.account
        positions=[]
        equity=a['cash']
        for p in a['positions']:
            quote=self.quote(p['coin'],stamp)
            change=(quote-p['entry'])*p['side']*p['size']/p['entry']*(5-p['hits'])/5 if quote else None
            if change is not None:
                equity+=change
            positions.append(dict(p, price=quote, total=p['pnl']+change if quote else None))
        status=self.snapshot(stamp)
        _, summary = current_report()
        if self.storage_error:
            status['error']='Unable to save account. Check write access.'
        return dict(**status, positions=positions,history=a['history'][:100], cash=a['cash'],
                    free=self.available(), auto=a['auto'],size=a['size'], lastAuto=a['lastAuto'],
                    equity=equity if all(p['price'] for p in positions) else None,
                    backtest=summary is not None, backtestSummary=summary)

class Server(ThreadingHTTPServer):
    # On Windows, address reuse lets a second instance share the port and the account file.
    allow_reuse_address = os.name != 'nt'

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def send(self,content,kind='application/json',status=200):
        self.send_response(status)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Content-Length',str(len(content)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','SAMEORIGIN')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(content)
    def allowed(self):
        return self.headers.get('Host') in (f'{HOST}:{PORT}',f'localhost:{PORT}')
    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        path=urlsplit(self.path)
        if path.path in ('/api/state','/api/coins'):
            try:
                query=parse_qs(path.query,max_num_fields=3)
                with LOCK:
                    stamp=now()
                    if path.path=='/api/coins':
                        payload=dict(coins=sim.board.directory(sim,stamp),stamp=stamp)
                    else:
                        payload=sim.state(stamp)
                        if 'watch' in query:
                            coins=query['watch'][0].split(',')
                            interval=query.get('interval',['15m'])[0]
                            payload['panels']=sim.board.panels(sim,coins,interval,stamp)
                self.send(json.dumps(payload,allow_nan=False,separators=(',',':')).encode())
            except ValueError:
                self.send(b'{"error":"Invalid screen request"}',status=400)
        elif path.path=='/backtest-report.html':
            page, _ = current_report()
            if page is None:
                return self.send_error(404)
            self.send(page.read_bytes(),'text/html')
        elif path.path in ('/','/app.js','/style.css','/chart.html','/board.js','/board.css','/lightweight-charts.js','/THIRD-PARTY.txt'):
            name=path.path[1:] or 'index.html'
            self.send((ROOT/name).read_bytes(),{'html':'text/html','css':'text/css','js':'text/javascript','txt':'text/plain'}[name.split('.')[-1]])
        else:
            self.send_error(404)
    def do_POST(self):
        if not self.allowed() or self.path!='/api/paper' or self.headers.get('Origin')!='http://'+self.headers['Host'] or self.headers.get('Content-Type')!='application/json':
            return self.send_error(403)
        try:
            length=int(self.headers.get('Content-Length',0))
            if not 0<length<2048:
                raise ValueError('Invalid size')
            req=json.loads(self.rfile.read(length))
            if not isinstance(req,dict):
                raise ValueError('Invalid action')
            with LOCK:
                sim.action(req,now())
                data=json.dumps(sim.state(now())).encode()
            self.send(data)
        except (ValueError,TypeError,OverflowError) as e:
            self.send(json.dumps(dict(error=str(e))).encode(),status=400)
        except OSError:
            self.send(b'{"error":"Could not save paper account. Check folder permissions."}',status=500)

if __name__=='__main__':
    try:
        server=Server((HOST,PORT),Handler)
    except OSError:
        with urllib.request.urlopen(URL+'/api/state',timeout=2) as response:
            if 'signals' not in json.load(response):
                raise
        webbrowser.open(URL)
        sys.exit()
    sim=Simulator(FILE)
    threading.Thread(target=chart_worker,args=(sim,LOCK),daemon=True).start()
    for fn in (stream,poll,spreads,scan,funding):
        threading.Thread(target=fn,args=(sim,),daemon=True).start()
    print(f'Pulse paper trading at {URL}\nKeep this window open for price checks and simulated trades. Ctrl+C to stop.',flush=True)
    if '--no-browser' not in sys.argv:
        webbrowser.open(URL)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
