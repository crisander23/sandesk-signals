# Pulse · Live crypto futures scanner

Double-click **Start.cmd** to open [Pulse](http://127.0.0.1:8765/). Keep the local server running and your PC awake. Python 3.10+ and an internet connection are needed. For WebSocket streaming on a new computer run `python -m pip install -r requirements.txt` from this folder. Pulse can also run using only Python with periodic public price snapshots. No exchange credentials are required.

See [AGENTS.md](AGENTS.md) for the contributor guide, architecture, test commands and baseline comparison notes.

## Choose your screens

Open [Multi-view](http://127.0.0.1:8765/#screens) and select **2**, **4**, **6** or **9** charts. You can also add and remove charts one at a time. The browser remembers your choices on this device.

- Click **Add coin** or the symbol at the top of a panel. Type a ticker such as BTC or a pair such as ETH/USDT. Use **Top signals** to narrow the list to ranked setups. Selecting a coin already in another panel swaps the two.
- Choose **1m**, **5m**, **15m**, **1h** or **4h** and switch between candles and a line chart. Each panel uses Binance data and [TradingView Lightweight Charts™](https://www.tradingview.com/lightweight-charts/). Chart times are UTC. The percentage is the 24-hour price change. Price updates can arrive between candle updates.
- Use the expand icon for a single chart and **All screens** to return. Open **TradingView** for a larger chart with indicators. **View signal** opens the ranked entry, targets and stop. **Trade open** takes you to your existing paper position.
- All active coin pairs can be watched. A **No signal** label means the coin is outside the current top setups. Selecting a coin or interval leaves the hourly scanner and automatic trading rules unchanged.

TradingView's own Paper Trading account and the Pulse simulator have separate balances, positions and order histories. Orders do not sync between them.

## Backtest the scanner

On [Signals](http://127.0.0.1:8765/#signals), **Auto-trade backtest** shows the historical win rate, closed trades and net USDT across the strategy. Choose **View report** to filter by coin or direction, view the performance chart and export trades. The same report is available from **Paper trades**.

The [bundled baseline report](reports/baseline.html) opens in a browser after download. It covers 515 contracts from September 27 to December 26, 2026 at 06:00 UTC. Auto-trade finished 104 trades with 29 wins, 75 losses and one additional position still open. The win rate was **27.9%**, net closed P&L was **−509.84 USDT** and maximum drawdown on closed trades was **1,226.81 USDT**. This is historical performance across all coins. It does not estimate the probability of success for the selected coin.

Run **Backtest.cmd** on Windows or `python -B backtest.py --days 90 --open`. Choose 1–365 days. The default covers 90 days ending at the latest completed UTC hour. Allow several minutes for the first download. Public candle data is cached in `.backtest-cache`, which can be removed between runs. A successful run replaces the local `backtest-report.html` and updates both pages automatically. Removing that local file restores the bundled baseline. The replay runs separately from your account.

**Auto-trade** takes rank 1 when flat at the hour boundary. The two other views test each qualifying hourly entry independently, including repeat and overlapping signals. A win means positive net P&L on a fully closed position after fees. Open trades stay out of the win rate. Choose a direction or coin to inspect a subset of the original simulation. **Download CSV** exports the filtered trades with all five targets.

The replay uses current listings and tick sizes, which introduces survivorship bias. It checks completed hourly history, enters at the next hourly open, and uses candle extremes for exits. When both sides are touched in a candle it checks one-minute data and assumes stop first for unresolved ties. Historical spreads, live scan timing, funding, slippage beyond opening gaps and latency are omitted. Results describe a simulation and can differ from live paper performance.

## Live prices

**Live** indicates a current [Binance WebSocket](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/Connect) connection. Pulse monitors market-wide mini tickers and subscribes to aggregate trades for open positions. The page checks the local server every second. Quote age appears beside the entry price. A quote may update without a price change.

**Polling** means Pulse is using [Binance REST prices](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Symbol-Price-Ticker-v2) roughly every three seconds while the stream is unavailable. On loss of both feeds new signals stop. Quotes older than 15 seconds cannot open or close positions. There is no fabricated price fallback. Gaps can miss stops or targets. The simulator resumes with fresh quotes after downtime and does not replay missed moves.

## How Pulse chooses signals

Pulse refreshes the [active contract directory](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Exchange-Information) every five minutes. It checks one USDT perpetual per coin and excludes stock, commodity, FX, index, dated and duplicate contracts. A future coin without an active USDT perpetual would be outside this scanner.

Each hourly close triggers a full, rate-limited refresh. An initial scan usually takes about a minute. Active positions keep updating during scans. The scanner caches closed-bar calculations locally for the current hour. New automatic entries wait for a complete scan. If history requests fail, missing coins are retried and the interface reports partial coverage. A coin with a gap in its recent hourly history is skipped, as in the backtest, and does not hold up the others.

1. Require 100 or more consecutive closed hourly candles, at least 10 million USDT turnover in the last 24 complete hours, and 14-hour average true range (ATR) between 0.25% and 5% of the close.
2. For a long, require the last close above the 20-hour exponential moving average (EMA), the 20 above the 50, and the 20 rising over three hours. Require the 8 EMA above the 21 EMA on closed four-hour bars as well. Reverse those comparisons for a short. Require hourly EMA separation of at least 0.5 ATR and a net 12-hour move in the trend direction.
3. Rank up to 40 points for hourly EMA separation (capped at 2.5 ATR), 30 for the directional 12-hour move divided by the total absolute hourly moves, 15 for recent turnover relative to a typical three-hour period, and 15 for log-scaled 24-hour turnover. The cutoff is 70/100 (`MIN_SCORE` in `markets.py`). The bundled baseline report was made with the earlier cutoff of 50. These are experimental rules. The score measures fit, with no verified win rate.
4. Recheck the last price and the latest bid and ask. Require price on the trend side within 2 ATR of the 20 EMA, spread at most 0.10%, book age at most 20 seconds and last price within 0.30% of the midpoint. Round levels to the contract tick. Show up to three passing setups in rank order. No qualifying setup means no new entry.

## Paper trading only

- Use the ranked coin buttons to switch signals. The copy button includes the quote time in UTC. The [TradingView chart](https://www.tradingview.com/widget-docs/widgets/charts/advanced-chart/) is for viewing only. The simulator uses Binance data and its own local paper account.
- **Paper trade** opens a simulated position at the latest qualifying price when confirmed. Levels move until entry. **Paper trades → Levels & fills** shows the fixed targets and stop for each position. The stop is 1.5 ATR from entry. Targets are 1, 1.5, 2, 2.5 and 3 times that distance. Each target closes 20% of the original size. The stop closes the remainder at the observed price, which may be worse than the stop level.
- **Auto-trade** is off for new accounts. Enabling it can open a trade immediately on the top available signal, skipping held coins. It allows one automatic position at a time and at most one automatic entry per UTC hour. A setup can repeat in a later hour. Turning auto-trade off keeps current positions and exits active.
- Starting balance is 10,000 virtual USDT. Percentages show gross moves at 1×. Account results include an assumed 0.05% fee per fill, half the live bid-ask spread, and assumed slippage of 0.03% per fill or 0.10% on stops. Fill prices shown exclude these costs. Settled Binance funding is charged or credited on the size still open, including settlements missed while Pulse was off. Trades opened before this change have no entry spread or slippage. The backtest includes fees only, so its results are not directly comparable. Liquidation, order book depth and execution latency are omitted.
- Closing the browser leaves the server active. To stop a server launched via Start.cmd, press Ctrl+C in its window. Positions and auto-trade settings persist in `paper-account.json` beside the program. To upgrade an existing installation, keep that file and replace only the program files.
