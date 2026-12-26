"use strict";
const $ = (s) => document.querySelector(s);
const paths = {
  wallet: "M4 5h14v4M4 5a2 2 0 0 0 0 4h17v12H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM21 13h-6v4h6",
  info: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 16v-5M12 7.5v.1",
  copy: "M9 9h12v12H9zM15 5V3H3v12h2",
  target: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z",
  shield: "M12 2 3.5 6v5c0 5 4.5 9 8.5 11 4-2 8.5-6 8.5-11V6zM9 12h6",
  up: "M4 17 11 10l4 4 6-8M15 6h6v6",
  down: "M4 7 11 14l4-4 6 8M15 18h6v-6",
  chart: "M5 3v4m0 9v5M2.5 7h5v9h-5zM13 1v3m0 9v4M10.5 4h5v9h-5zM20 7v4m0 8v3M18 11h4v8h-4z",
  trade: "M3 7h17l-4-4M21 17H4l4 4",
  close: "M6 6l12 12M18 6 6 18",
  wave: "M2 12h5l3-8 4 16 3-10 2 2h3",
};
const icon = (name, n = 18) =>
  '<svg aria-hidden="true" width="' +
  n +
  '" height="' +
  n +
  '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="' +
  paths[name] +
  '"/></svg>';
document
  .querySelectorAll("[data-i]")
  .forEach((el) => (el.innerHTML = icon(el.dataset.i, el.dataset.i === "wallet" ? 22 : 16)));
const logos = {
  AVAX: [
    "#e84142",
    '<path d="M10 30Q8 30 9 28L18 11Q20 8 21.5 11L24 16Q25 17 24 19L18 29Q17 30 16 30ZM23 30Q21 30 22 28L26 21Q27 19 28 21L32 28Q33 30 31 30Z"/>',
  ],
  BTC: [
    "#f7931a",
    '<text transform="rotate(14 20 20)" x="20" y="29" font-size="26" font-weight="bold" text-anchor="middle">₿</text>',
  ],
  ETH: [
    "#637eef",
    '<path d="M20 4 10 21 20 26 30 21ZM10 23 20 36 30 23 20 29Z"/><path fill="#293a89" opacity=".5" d="M20 4v22l10-5ZM20 29v7l10-13Z"/>',
  ],
  SOL: [
    "#08090c",
    '<path fill="#5afac5" d="M11 10h22l-5 5H6z"/><path fill="#6bb5ea" d="M6 18h22l5 5H11z"/><path fill="#bc73fa" d="M11 26h22l-5 5H6z"/>',
  ],
  XRP: [
    "#303745",
    '<path d="M6 10h5l5 5q4 4 8 0l5-5h5l-8 8q-6 5-12 0zM6 30h5l5-5q4-4 8 0l5 5h5l-8-8q-6-5-12 0z"/>',
  ],
  BNB: [
    "#f3b91d",
    '<path d="M20 5 30 15 26 19 20 13 14 19 10 15ZM20 35 30 25 26 21 20 27 14 21 10 25ZM4 20l4-4 4 4-4 4ZM16 20l4-4 4 4-4 4ZM28 20l4-4 4 4-4 4Z"/>',
  ],
  DOGE: ["#c6a543", '<text x="20" y="29" font-size="26" font-weight="bold" text-anchor="middle">Ð</text>'],
  LINK: [
    "#315be8",
    '<path fill-rule="evenodd" d="M20 5 33 12v16L20 35 7 28V12ZM20 11 12 15v10l8 4 8-4V15Z"/>',
  ],
  ADA: [
    "#194db8",
    [0, 1, 2, 3, 4, 5]
      .map(
        (k) =>
          '<g transform="rotate(' +
          k * 60 +
          ' 20 20)"><circle cx="20" cy="14" r="2.6"/><circle cx="20" cy="6" r="1.1"/><circle cx="26" cy="10" r="1.5"/></g>',
      )
      .join(""),
  ],
  SUI: [
    "#439be4",
    '<path fill="none" stroke="white" stroke-width="2.5" d="M20 6Q9 20 10 24a10 10 0 1 0 20 0Q30 19 20 6ZM15 14Q13 20 20 22T26 31"/>',
  ],
};
function monogram(name) {
  const letters = Array.from(name.replace(/^\d+/, "") || name)
    .slice(0, 2)
    .join("");
  const colors = ["#5065c7", "#007e73", "#9863e7", "#bd5158", "#3979bb", "#b45726", "#685acc"];
  const hash = Array.from(name).reduce((n, c) => (n * 31 + c.codePointAt(0)) % 8191, 0);
  return [
    colors[hash % colors.length],
    '<text x="20" y="26" text-anchor="middle" font-size="16" font-weight="700">' + letters + "</text>",
  ];
}
function badge(code) {
  const [color, mark] = Object.hasOwn(logos, code) ? logos[code] : monogram(code);
  return (
    '<svg class="logo" viewBox="0 0 40 40" fill="white" aria-hidden="true"><circle cx="20" cy="20" r="20" fill="' +
    color +
    '"/>' +
    mark +
    "</svg>"
  );
}
function coin(s) {
  const up = s.side === 1;
  return (
    '<div class="coin ' +
    (s.coin.length > 7 ? "long-name" : "") +
    '">' +
    badge(s.coin) +
    "<b>" +
    s.coin +
    '<em>/USDT</em></b><span class="side ' +
    (up ? "" : "down") +
    '">' +
    icon(up ? "up" : "down", 16) +
    (up ? "LONG" : "SHORT") +
    "</span></div>"
  );
}
const fmt = (x, d = 2) =>
  x == null ? "—" : x.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const net = (x) =>
  '<strong class="' +
  (x == null ? "" : x >= 0 ? "green" : "red") +
  '">' +
  (x > 0 ? "+" : "") +
  fmt(x) +
  "</strong>";
const when = (t) =>
  new Date(t).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
const button = (act, text, cls = "") =>
  '<button type="button" class="' + cls + '" data-act="' + act + '">' + text + "</button>";
function spark(s) {
  const prices = [...s.series, s.entry],
    lo = Math.min(...prices),
    hi = Math.max(...prices);
  const points = prices.map((p, i) => [i * 7, 66 - ((p - lo) / (hi - lo || 1)) * 60]);
  const last = points[points.length - 1],
    color = last[1] <= points[0][1] ? "#56e6b1" : "#ff7c8e";
  const line = "M" + points.join(" L");
  return (
    '<svg class="spark" viewBox="0 0 264 80" preserveAspectRatio="none" role="img" aria-label="Previous 36 hourly closes and latest price"><title>36 hourly closes and latest price</title><defs><linearGradient id="fill" x2="0" y2="1"><stop stop-color="' +
    color +
    '" stop-opacity=".21"/><stop offset="1" stop-color="' +
    color +
    '" stop-opacity="0"/></linearGradient></defs><path fill="url(#fill)" d="' +
    line +
    'V80H0Z"/><path fill="none" stroke="' +
    color +
    '" stroke-linejoin="round" stroke-width="2" vector-effect="non-scaling-stroke" d="' +
    line +
    '"/><g fill="' +
    color +
    '"><circle cx="' +
    last[0] +
    '" cy="' +
    last[1] +
    '" r="8" opacity=".14"/><circle cx="' +
    last[0] +
    '" cy="' +
    last[1] +
    '" r="3.5"/></g></svg>'
  );
}
function levels(s) {
  return [...s.tp, s.stop]
    .map((p, i) => {
      let loss = i === 5,
        pct = (Math.abs(p - s.entry) / s.entry) * 100;
      return (
        '<div class="level ' +
        (loss ? "loss" : "") +
        '"><b>' +
        icon(loss ? "shield" : "target", 16) +
        (loss ? "Stop loss" : "TP " + (i + 1)) +
        '</b><div class="track"><i style="width:' +
        Math.min(100, Math.abs((p - s.entry) / (s.tp[4] - s.entry)) * 100) +
        '%"></i></div><strong>' +
        fmt(p, s.d) +
        "</strong><span>" +
        (loss ? "−" : "+") +
        fmt(pct) +
        "%</span></div>"
      );
    })
    .join("");
}
let state,
  selected = "",
  signal = null,
  offline = false,
  post = false,
  timer,
  sequence = 0;
const box = $("dialog");
function blank(title, body, extra = "") {
  return (
    '<div class="empty">' +
    icon("wave", 34) +
    "<h2>" +
    title +
    "</h2><p>" +
    body +
    "</p>" +
    extra +
    "</div>"
  );
}
function showBacktest(visible) {
  const panel = $("#signal-report");
  panel.hidden = !visible || !state;
  if (panel.hidden) return;
  const r = state.backtestSummary;
  const signature = JSON.stringify(r || null);
  if (panel.dataset.signature === signature) return;
  panel.dataset.signature = signature;
  if (!r) {
    panel.innerHTML = '<small>Run Backtest.cmd to generate a historical report.</small>';
    return;
  }
  const end = new Date(r.end).toLocaleDateString("en-US", {
    month: "short", day: "numeric", year: "numeric", timeZone: "UTC",
  });
  const rate = r.closed ? fmt((100 * r.wins) / r.closed, 1) + "%" : "—";
  panel.innerHTML = `
    <div class="history-label"><b>Auto-trade backtest</b><small>${r.days} days · Ended ${end}</small></div>
    <div><small>Win rate</small><strong>${rate}</strong></div>
    <div><small>Closed trades</small><strong>${fmt(r.closed, 0)}</strong></div>
    <div><small>Net USDT</small>${net(r.closed ? r.net : null)}</div>
    <a href="/backtest-report.html" target="_blank" rel="noopener"
       aria-label="View full backtest report in a new tab">View report ↗</a>`;
}
function ticket() {
  if (!state?.signals.some((s) => s.coin === selected)) selected = "";
  signal = state?.signals.find((s) => s.coin === selected) || state?.signals[0];
  if (offline) return blank("Connection paused", "Start Pulse on this computer to resume updates.");
  if (!state || state.loading)
    return blank(
      "Scanning Binance Futures…",
      state?.total
        ? state.count + " of " + state.total + " coins checked. Ranking starts after this pass."
        : "Loading active USDT perpetuals and live prices.",
      state?.total ? '<progress max="' + state.total + '" value="' + state.count + '"></progress>' : "",
    );
  if (!state.count || state.mode === "offline")
    return blank(
      "Waiting for fresh data",
      "Signals will resume when Binance prices and hourly candles are available.",
    );
  if (!signal)
    return blank(
      "No qualifying signals",
      "Watching " + state.count + " coins. Waiting for a strong trend with a fresh quote and tight spread.",
    );
  const s = signal,
    open = state.positions.some((p) => p.coin === s.coin);

  let tabs =
    state.signals.length > 1
      ? '<div class="tabs">' +
        state.signals
          .map((a, i) =>
            button(
              "pick-" + a.coin,
              '<span class="place">#' +
                (i + 1) +
                "</span> " +
                a.coin +
                '<span class="' +
                (a.side === 1 ? "green" : "red") +
                '">' +
                (a.side === 1 ? "↗" : "↘") +
                "</span>",
              a.coin === s.coin ? "active" : "",
            ),
          )
          .join("") +
        "</div>"
      : "";
  return (
    tabs +
    '<article class="card"><div class="hero"><div class="spread">' +
    coin(s) +
    '<button data-act="copy" title="Copy signal" aria-label="Copy signal" class="square">' +
    icon("copy") +
    '</button></div><div class="entry spread"><div><small>Entry price <span id="age"></span></small><div class="price">' +
    fmt(s.entry, s.d) +
    "<span>USDT</span></div></div>" +
    spark(s) +
    '</div></div><div class="levels">' +
    levels(s) +
    '</div><div class="bot">' +
    button("chart", icon("chart") + "TradingView") +
    button(open ? "view" : "open", icon("trade") + (open ? "View trade" : "Paper trade"), "primary") +
    "</div></article>"
  );
}
function position(p) {
  const closed = !!p.closed;
  return (
    '<article class="card position"><div class="spread">' +
    coin(p) +
    net(closed ? p.pnl : p.total) +
    '</div><div class="info"><span>Entry ' +
    fmt(p.entry, p.d) +
    "</span><span>" +
    (closed ? p.reason : "Last " + fmt(p.price, p.d)) +
    "</span><span>" +
    p.hits +
    '/5 targets</span></div><div class="spread" style="margin-top:14px"><small>' +
    p.source +
    " · " +
    when(p.opened) +
    "</small>" +
    (closed ? "<small>" + when(p.closed) + "</small>" : button("close-" + p.id, "Close trade")) +
    '</div><details data-id="' +
    p.id +
    '"><summary>Levels &amp; fills</summary><div class="hint">' +
    fmt(p.size) +
    " USDT · Fees paid " +
    fmt(p.fees, 4) +
    " · Spread and slippage " +
    fmt(p.costs || 0, 4) +
    " · Funding " +
    (p.funding < 0 ? "received " : "paid ") +
    fmt(Math.abs(p.funding || 0), 4) +
    "</div>" +
    [...p.tp, p.stop]
      .map(
        (x, i) =>
          '<div class="spread"><span class="' +
          (i === 5 ? "red" : "green") +
          '">' +
          (i === 5 ? "Stop loss" : "TP " + (i + 1) + (i < p.hits ? " ✓" : "")) +
          "</span>" +
          fmt(x, p.d) +
          "</div>",
      )
      .join("") +
    p.fills
      .map(
        (f) =>
          '<div class="spread"><small>' +
          when(f.time) +
          " · " +
          f.reason +
          " @ " +
          fmt(f.price, p.d) +
          "</small>" +
          net(f.pnl) +
          "</div>",
      )
      .join("") +
    "</details></article>"
  );
}
function trades() {
  if (!state) return blank("Connecting…", "Waiting for the paper account.");
  return (
    '<section class="card summary"><div><small>Equity · USDT</small><b>' +
    fmt(state.equity) +
    "</b></div><div><small>Free balance</small><b>" +
    fmt(state.free) +
    "</b></div><div><small>Total P&amp;L</small><b>" +
    net(state.equity == null ? null : state.equity - 10000) +
    "</b></div></section>" +
    (state.auto
      ? '<p class="hint">Auto-trade on · ' +
        fmt(state.size) +
        " USDT per trade · One automatic entry per hour at most.</p>"
      : "") +
    (state.backtest
      ? '<p class="hint"><a style="color:var(--accent)" href="/backtest-report.html" target="_blank" rel="noopener">View backtest and win rate ↗</a> · Historical simulation</p>'
      : '<p class="hint">Run Backtest.cmd to see historical win rates here.</p>') +
    "<h3>Open trades</h3>" +
    (state.positions.map(position).join("") ||
      blank("No open trades", "Choose a signal or enable auto-trade.", button("back", "View signals"))) +
    "<h3>Recent history</h3>" +
    (state.history.map(position).join("") || '<p class="hint">Closed trades will appear here.</p>')
  );
}
function render() {
  const account = location.hash === "#trades";
  const grid = multi.active();
  $("#title").textContent = grid ? "Multi-view" : account ? "Paper trades" : "Futures signals";
  document.title = "Pulse · " + $("#title").textContent;
  document.body.classList.toggle("multi", grid);
  const helpBtn = $('[data-act="help"]');
  helpBtn.title = grid ? "How to use multi-view" : "How signals work";
  helpBtn.setAttribute("aria-label", helpBtn.title);
  $("#board").hidden = !grid;
  showBacktest(!grid && !account);
  $("#content").hidden = grid;
  $("#screens").classList.toggle("active", grid);
  $("#signals").classList.toggle("active", !account && !grid);
  $("#trades").classList.toggle("active", account);
  $("#badge").textContent = state?.positions.length || "";
  $("#balance").textContent = (offline ? "—" : fmt(state?.equity)) + " USDT";
  $(".auto").setAttribute("aria-checked", String(!!state?.auto));
  $(".auto").disabled = offline || !state;
  $("#warning").hidden = !offline && !state?.error;
  $("#warning").textContent = offline
    ? "Disconnected. Account data may be out of date."
    : state?.error || "";
  const active = state?.mode && state.mode !== "offline" && !offline;
  $("#source").innerHTML =
    (!active
      ? offline
        ? "Offline"
        : state?.loading || !state
          ? "Connecting"
          : "Waiting"
      : state.mode === "stream"
        ? '<b title="Binance WebSocket">Live</b>'
        : '<b title="Binance price snapshots">Polling</b>') +
    (grid ? " <span>·</span> Binance Futures" : " <span>·</span> Binance <span>·</span> 1h") +
    (state?.total ? " <span>·</span> " + state.total + " coins" : "");
  multi.render(state, offline);
  if (grid) return;
  const keep = [...document.querySelectorAll("details[open]")].map((d) => d.dataset.id);
  const focus = document.activeElement?.closest("#content [data-act]")?.dataset.act;
  const html = account ? trades() : ticket();
  if ($("#content")._prev !== html) {
    $("#content").innerHTML = html;
    $("#content")._prev = html;
    for (const d of document.querySelectorAll("details")) d.open = keep.includes(d.dataset.id);
    if (focus)
      document.querySelector('#content [data-act="' + focus + '"]')?.focus({ preventScroll: true });
  }
  const age = $("#age");
  if (age && signal && state) {
    const secs = Math.max(0, Math.floor((state.stamp - signal.time) / 1000));
    age.textContent = "· " + (secs === 0 ? "just now" : secs + "s ago");
    age.title = "Binance quote · " + when(signal.time);
  }
}
function toast(msg) {
  clearTimeout(timer);
  $("#toast").textContent = msg;
  $("#toast").hidden = false;
  timer = setTimeout(() => ($("#toast").hidden = true), 3200);
}
function modal(title, html, wide = false) {
  box.classList.toggle("wide", wide);
  box.classList.remove("picker");
  $("#modal").innerHTML =
    '<div class="spread"><h2>' +
    title +
    '</h2><button data-act="dismiss" aria-label="Close" class="bare">' +
    icon("close", 22) +
    "</button></div>" +
    html;
  box.showModal();
}
box.onclose = () => {
  if (box.open) return;
  box.classList.remove("picker");
  $("#modal").replaceChildren();
};
async function refresh() {
  if (post || refresh.busy) return;
  refresh.busy = true;
  let id = ++sequence;
  try {
    const r = await fetch("/api/state" + multi.query(), { signal: AbortSignal.timeout(4000) });
    if (!r.ok) throw Error();
    const next = await r.json();
    if (id !== sequence) return;
    state = next;
    offline = false;
  } catch {
    if (id !== sequence) return;
    offline = true;
  } finally {
    refresh.busy = false;
  }
  render();
}
async function submit(data) {
  if (post) return;
  post = true;
  sequence++;
  const btn = $("dialog .primary");
  if (btn) btn.disabled = true;
  try {
    const r = await fetch("/api/paper", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
      signal: AbortSignal.timeout(6000),
    });
    const next = await r.json();
    if (!r.ok) throw Error(next.error || "Could not update paper account.");
    state = next;
    if (multi.active()) setTimeout(refresh, 0);
    offline = false;
    box.close();
    if (data.action === "open") location.hash = "trades";
    toast(
      {
        open: "Paper trade opened",
        close: "Paper trade closed",
        enable: "Auto-trade enabled",
        disable: "Auto-trade off · Existing exits stay active",
      }[data.action],
    );
    render();
  } catch (e) {
    const msg = e.name === "Error" ? e.message : "Check the paper account before retrying.";
    if ($("#error")) $("#error").textContent = msg;
    else toast(msg);
  } finally {
    post = false;
    if (btn) btn.disabled = false;
  }
}
function form(title, body, action, label, amount) {
  modal(
    title,
    "<form>" +
      body +
      (amount
        ? '<label>Trade size in USDT<input type="number" name="size" min="10" max="10000" step="0.01" value="' +
          amount +
          '" required></label><small style="margin-top:6px">' +
          fmt(state.free) +
          " USDT free · 1× · 0.05% fee per fill plus trading costs</small>"
        : "") +
      '<p id="error" role="alert" class="red"></p><button type="submit" class="primary">' +
      label +
      "</button></form>",
  );
  $("dialog form").onsubmit = (e) => {
    e.preventDefault();
    if (amount) action.size = Number(e.currentTarget.elements.namedItem("size").value);
    submit(action);
  };
}
function openChart(code, tf = "1h") {
  const interval = { "1m": "1", "5m": "5", "15m": "15", "1h": "60", "4h": "240" }[tf];
  const name = encodeURIComponent(code);
  const url = "https://www.tradingview.com/chart/?symbol=BINANCE%3A" + name + "USDT.P&interval=" + interval;
  modal(
    code + "/USDT · " + tf,
    '<p style="margin-bottom:12px"><a class="ext" target="_blank" rel="noopener" href="' +
      url +
      '">Open in TradingView ↗</a></p><iframe title="TradingView chart" src="/chart.html?tf=' +
      interval +
      "#" +
      name +
      '"></iframe>',
    true,
  );
}
document.addEventListener("click", async (e) => {
  const a = e.target.closest("[data-act]")?.dataset.act;
  if (!a) return;
  const s = signal;
  if (a === "dismiss") box.close();
  if (a === "back") location.hash = "signals";
  if (a === "view") location.hash = "trades";
  if (a.startsWith("pick-")) {
    selected = a.slice(5) === state.signals[0]?.coin ? "" : a.slice(5);
    render();
  }
  if (a === "help") {
    if (multi.active()) return multi.help();
    const f = state?.filters || {},
      n = state?.count || 0;
    const liquid = n - (f.young || 0) - (f.gap || 0) - (f.invalid || 0) - (f.volume || 0);
    const trend = liquid - (f.range || 0) - (f.trend || 0) - (f.strength || 0);
    modal(
      "How signals are ranked",
      `
      <div class="copytext">
        <p>Binance USDT crypto perpetuals · ${state?.mode === "stream" ? "Streaming prices" : state?.mode === "poll" ? "Polling prices" : "Waiting for prices"}</p>
        <div class="stats">
          <div>Coins checked <b>${n} / ${state?.total || 0}</b></div>
          <div>History and volume passed <b>${liquid}</b></div>
          <div>Trend and score passed <b>${trend}</b></div>
          <div>Live price and spread passed <b>${f.passed || 0}</b></div>
        </div>
        <p>Pulse checks listings every five minutes and recalculates trends after each hourly close. Each coin needs 100 closed hours and 10 million USDT in turnover over the last 24 closed hours.</p>
        <p>Long requires the close above a rising 20-hour EMA above the 50-hour EMA, plus a bullish 8/21 EMA trend on the 4-hour chart. Short reverses those tests.</p>
        <p>The score weighs trend separation (40), directional movement (30), recent trading activity (15) and turnover (15). Only the top three scoring at least 70/100 can appear. This score is not a win probability.</p>
        <p>Live entries must be within two average true ranges (ATR) of the faster hourly average with a spread of at most 0.10%. Quotes expire after 15 seconds. The small chart shows the last 36 hourly closes and latest price.</p>
        <p>Levels update until entry. The stop is 1.5 ATR away. The five targets are 1, 1.5, 2, 2.5 and 3 times that distance. Each closes 20%. The stop exits the remainder at the observed price.</p>
        <p>The account starts at 10,000 virtual USDT. Percentages are gross moves at 1×. Account results include a 0.05% fee, half the live spread and assumed slippage on each fill (0.03%, or 0.10% on stops), plus actual Binance funding. The backtest includes fees only. Data gaps can miss crossings. TradingView supplies charts only.</p>
      </div>`,
    );
  }
  if (a === "chart") openChart(s.coin);
  if (a === "copy") {
    const msg = [
      s.coin + "/USDT · " + (s.side === 1 ? "LONG" : "SHORT") + " · Perpetual · 1h",
      "Entry " + s.entry.toFixed(s.d),
      ...s.tp.map((x, i) => "TP " + (i + 1) + "  " + x.toFixed(s.d)),
      "Stop loss " + s.stop.toFixed(s.d),
      "Paper signal · " + new Date(s.time).toISOString(),
    ].join("\n");
    try {
      await navigator.clipboard.writeText(msg);
      toast("Signal copied");
    } catch {
      modal("Copy signal", "<pre>" + msg + "</pre>");
    }
  }
  if (a === "open")
    form(
      "Open paper trade",
      coin(s) +
        '<p class="copytext">Entry near ' +
        fmt(s.entry, s.d) +
        " USDT · Stop " +
        fmt(s.stop, s.d) +
        '</p><p class="copytext">Uses the latest price at confirmation. Targets and stop lock at that fill. Each target closes 20%.</p>',
      { action: "open", coin: s.coin, hour: s.hour, side: s.side, entry: s.entry },
      "Open paper trade",
      1000,
    );
  if (a === "auto") {
    if (state.auto)
      form(
        "Turn off auto-trade?",
        '<p class="copytext">No new automatic positions will open. Current trades keep their targets and stop loss.</p>',
        { action: "disable" },
        "Turn off auto-trade",
      );
    else
      form(
        "Enable auto-trade?",
        '<p class="copytext">Pulse can open one automatic paper trade immediately on the highest-ranked available signal. Only one automatic position can be open, with at most one automatic entry per UTC hour.</p><p class="copytext">Each target closes 20%. The stop closes the rest. The setting is saved. Trading runs while the local server is on, even with this tab closed, and resumes on restart.</p>',
        { action: "enable" },
        "Enable auto-trade",
        state.size,
      );
  }
  if (a.startsWith("close-")) {
    const p = state.positions.find((p) => p.id === a.slice(6));
    if (p)
      form(
        "Close " + p.coin + "/USDT?",
        '<p class="copytext">Close the remaining ' +
          (5 - p.hits) * 20 +
          "% at the latest paper price. The current estimate before exit costs is " +
          fmt(p.total) +
          " USDT including previous fills.</p>",
        { action: "close", id: p.id },
        "Close paper trade",
      );
  }
});
window.onhashchange = () => {
  box.close();
  render();
  refresh();
  window.scrollTo(0, 0);
};
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) refresh();
});
render();
refresh();
setInterval(refresh, 1000);
