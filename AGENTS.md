# Pulse contributor guide

Pulse is a local crypto futures scanner with public Binance data, TradingView charts and a simulated account. The owner wants the Signals page to stay simple. It shows up to three ranked contracts, entry, LONG or SHORT, TP1–TP5 and stop loss. The separate backtest panel summarizes past auto-trades across all coins. The per-coin score measures rule fit and has no probability interpretation.

## Run and verify

Use Python 3.10+ in the repository root. The browser files have no build step.

```sh
python -m pip install -r requirements.txt
python -B -m unittest discover -s tests -v
node --check app.js
node --check board.js
python -B server.py --no-browser
```

Node is only used for the optional JavaScript syntax checks. Open [Signals](http://127.0.0.1:8765/#signals), [Multi-view](http://127.0.0.1:8765/#screens) and [Paper trades](http://127.0.0.1:8765/#trades). Windows users can run `Start.cmd`. The server listens on loopback port 8765. If another instance owns that port, the launcher can reopen that instance. Check which checkout is running before testing changes.

## Where to make changes

| Files | Responsibilities |
| --- | --- |
| `markets.py` | USDT perpetual universe, request pacing, hourly indicators, score and tick-rounded levels |
| `live.py` | Live data workers, quote freshness, spread checks, ranking and scan cache |
| `server.py` | Local HTTP routes, paper ledger, automatic entries and exits |
| `screens.py`, `board.js`, `board.css` | Multi-view candles, subscriptions, picker and browser preferences |
| `index.html`, `app.js`, `style.css` | Shared navigation, Signals, backtest strip and paper account |
| `chart.html`, `lightweight-charts.js`, `THIRD-PARTY.txt` | TradingView display, bundled chart library and license notices |
| `backtest.py`, `report-template.html` | Historical replay, interactive report and CSV export |
| `reports.py`, `reports/baseline.html` | Latest local report selection, cached summary and frozen comparison run |

`GET /api/state` returns scanner status, ranked signals, paper positions and `backtestSummary`. Add `?watch=BTC,ETH&interval=15m` for chart panels. `GET /api/coins` populates the picker. `GET /backtest-report.html` serves the selected report. The only write endpoint, `POST /api/paper`, changes local simulated positions or settings. Use an isolated temporary account for tests.

## Preserve the baseline

The [README](README.md) documents the rules and the September–December 2026 reference run. The bundled report has 104 closed auto-trades, 29 wins and −509.84 USDT after fees. Keep that snapshot intact for comparisons. It used a score cutoff of 50. The current cutoff is `markets.MIN_SCORE`, shared by the scanner and the replay. Run `python -B backtest.py --days 90 --open` to produce a rolling local report. The date range changes with the clock. A new run can differ because listings, price history and tick sizes change. The snapshot contains simulated fills and results. Exact reconstruction would also require the original candle inputs and listing metadata.

- Reuse `markets.analyze`, `Scanner.ranked`, `markets.levels` and the simulator’s fill accounting. If a rule changes, compare both execution paths and update the scanner cache version when cached indicators change.
- Use finished candles only for indicators. Keep hourly replay assumptions explicit. Each target closes 20% of the original position. Count a win only after the entire position closes with positive net P&L. Keep open positions out of the denominator.
- Live paper trades add spread, slippage and funding (`Simulator.friction`, `Simulator.settle`). `Replay.friction` returns zero so reports stay comparable with the baseline.
- Auto-trade takes one position at a time. The independent top-ranked and top-three views allow overlapping entries. Compare like-for-like periods, costs and position sizes. Record closed count, net P&L, drawdown and win rate. Reserve a separate period to check a proposed rule before drawing conclusions.
- Check that the Signals panel stays visible when no signal qualifies and that its values match the default report view. Test both a fresh checkout and a locally regenerated report. Check CSV exports and small screens after report UI changes.

## Protect local state

Keep `paper-account.json`, temporary writes, `.scan-cache.json`, `.backtest-cache/`, local reports, credentials and personal settings out of commits. The live user may have automatic paper trading enabled. Stopping the server interrupts price checks, and missed crossings are not replayed. Never use the live account for regression tests. TradingView Paper Trading has separate positions and balances. Pulse has no brokerage login or real order execution.
