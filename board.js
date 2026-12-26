"use strict";
// The watch list is local to the browser. It never sends a paper-trade action.
const multi = (() => {
  const key = "pulse.screens.v1";
  const presets = [2, 4, 6, 9],
    times = ["1m", "5m", "15m", "1h", "4h"];
  const defaults = ["BTC", "ETH", "SOL", "AVAX", "BNB", "XRP", "DOGE", "LINK", "SUI"];
  const valid = (c) => typeof c === "string" && /^[\p{L}\p{N}]{1,40}$/u.test(c);
  const ui = {
    plus: "M12 4v16M4 12h16",
    down: "M6 9l6 6 6-6",
    remove: "M6 6l12 12M18 6 6 18",
    expand: "M8 4H4v4M16 4h4v4M4 16v4h4M16 20h4v-4",
    restore: "M4 8h4V4M20 8h-4V4M8 20v-4H4M16 20v-4h4",
    search: "M21 21l-5-5M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0Z",
    trend: "M3 19 8 11 13 14 21 5",
    candles: "M6 3v5m0 10v3M3.5 8h5v10h-5zM17 2v3m0 9v6M14.5 5h5v9h-5z",
    external: "M6 18 18 6M7 6h11v11",
    right: "M9 6l6 6-6 6",
    back: "M20 12H4m7-7-7 7 7 7",
    check: "M4 13l5 5L20 6",
    reset: "M3 11a9 9 0 1 1 2 7M3 5v6h6",
    two: "M3 4h18v16H3zM12 4v16",
    four: "M3 3h18v18H3zM12 3v18M3 12h18",
    six: "M3 4h18v16H3zM9 4v16M15 4v16M3 12h18",
    nine: "M3 3h18v18H3zM9 3v18M15 3v18M3 9h18M3 15h18",
  };
  const glyph = (id, n = 17) =>
    `<svg width="${n}" height="${n}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.85"><path d="${ui[id]}"/></svg>`;
  const control = (id, label, body, cls = "") =>
    `<button type="button" class="${cls}" data-b="${id}" title="${label}" aria-label="${label}">${body}</button>`;
  const smallBtn = (id, label, ico) => control(id, label, glyph(ico), "tool");
  const active = () => location.hash === "#screens" || !location.hash;
  const unique = (list) => [...new Set(list.filter(valid))];
  const load = () => {
    try {
      return JSON.parse(localStorage.getItem(key)) || {};
    } catch {
      return {};
    }
  };
  const saved = load();
  let coins = Array.isArray(saved.coins) ? unique(saved.coins).slice(0, 9) : null;
  let reserve = Array.isArray(saved.reserve) ? unique(saved.reserve).slice(0, 9) : [];
  let interval = times.includes(saved.interval) ? saved.interval : "15m";
  let kind = saved.kind === "area" ? "area" : "candles";
  let focus = "",
    mounted = false,
    rows = [],
    symbolMenu = null,
    latest,
    disconnected = false;
  const panels = new Map();
  const visible = () => (focus ? [focus] : coins || defaults.slice(0, 4));
  const query = () =>
    active() && visible().length
      ? "?watch=" + encodeURIComponent(visible().join(",")) + "&interval=" + interval
      : "";
  function save() {
    if (!coins) return;
    try {
      localStorage.setItem(key, JSON.stringify({ coins, reserve, interval, kind }));
    } catch {
      toast("This browser could not save your screens.");
    }
  }
  function mount() {
    mounted = true;
    $("#board").innerHTML = `
      <div class="board-tools">
        <div class="board-left">
          <div class="switchset times" role="group" aria-label="Candle interval">
            ${times.map((t) => control("tf-" + t, t + " chart", t)).join("")}
          </div>
          <div class="switchset kinds" role="group" aria-label="Chart type">
            ${control("candles", "Candlestick chart", glyph("candles", 18))}
            ${control("area", "Line chart", glyph("trend", 18))}
          </div>
        </div>
        <div class="board-right">
          <div class="switchset layouts" role="group" aria-label="Screen count">
            ${presets.map((n, i) => control("layout-" + n, n + " screens", glyph(["two", "four", "six", "nine"][i], 16) + n)).join("")}
          </div>
          ${control("add", "Add coin", glyph("plus", 17) + "Add coin", "primary addcoin")}
          ${control("back", "Back to all screens", glyph("back") + "All screens", "all-screens")}
        </div>
      </div>
      <div class="screen-grid"></div>`;
  }
  function makeChart(el, p, data) {
    const LC = window.LightweightCharts;
    const chart = LC.createChart(el, {
      autoSize: true,
      layout: {
        background: { type: LC.ColorType.Solid, color: "#12171f" },
        fontFamily: '"Segoe UI",system-ui,sans-serif',
        textColor: "#8998ae",
        fontSize: 11,
        attributionLogo: true,
      },
      grid: { vertLines: { color: "#1d242e" }, horzLines: { color: "#222a35" } },
      rightPriceScale: {
        borderVisible: false,
        entireTextOnly: true,
        scaleMargins: { top: 0.1, bottom: 0.22 },
        minimumWidth: 58,
      },
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
        borderColor: "#26303b",
        rightOffset: 3,
        barSpacing: 8,
        minBarSpacing: 3,
        fixLeftEdge: true,
        fixRightEdge: false,
      },
      crosshair: {
        mode: LC.CrosshairMode.Normal,
        horzLine: { color: "#7388a1", labelBackgroundColor: "#36485d" },
        vertLine: { color: "#7388a1", labelBackgroundColor: "#36485d" },
      },
      handleScroll: {
        mouseWheel: false,
        pressedMouseMove: true,
        horzTouchDrag: true,
        vertTouchDrag: false,
      },
      handleScale: {
        mouseWheel: false,
        pinch: true,
        axisPressedMouseMove: true,
        axisDoubleClickReset: true,
      },
    });
    const priceFormat = { type: "price", precision: data.d, minMove: data.tick };
    const series =
      kind === "area"
        ? chart.addSeries(LC.AreaSeries, {
            priceFormat,
            lineColor: "#5ce8c4",
            topColor: "#48e1ba42",
            bottomColor: "#48e1ba00",
            lineWidth: 2,
          })
        : chart.addSeries(LC.CandlestickSeries, {
            priceFormat,
            upColor: "#42dcb0",
            downColor: "#ff758b",
            borderVisible: false,
            wickUpColor: "#42dcb0",
            wickDownColor: "#ff758b",
          });
    const vol = chart.addSeries(LC.HistogramSeries, {
      priceScaleId: "volume",
      priceFormat: { type: "volume" },
      lastValueVisible: false,
      priceLineVisible: false,
    });
    vol.priceScale().applyOptions({ scaleMargins: { top: 0.83, bottom: 0 } });
    const tip = p.el.querySelector(".ohlc");
    chart.subscribeCrosshairMove((param) => {
      const v = param.seriesData.get(series);
      if (!v || !param.point || param.point.y < 0) {
        tip.hidden = true;
        return;
      }
      tip.hidden = false;
      tip.textContent =
        v.value != null
          ? "Close " + fmt(v.value, data.d)
          : ["open", "high", "low", "close"]
              .map((k) => k[0].toUpperCase() + " " + fmt(v[k], data.d))
              .join("    ");
    });
    return { chart, series, vol, kind, interval, prev: [], d: data.d };
  }

  function barData(a) {
    const [time, open, high, low, close] = a;
    return kind === "area" ? { time, value: close } : { time, open, high, low, close };
  }
  function barVolume([time, open, , , close, value]) {
    return { time, value, color: close >= open ? "#36cba342" : "#ff71853e" };
  }
  function frame(p) {
    if (!p.graph || !p.graph.prev.length) return;
    const len = p.graph.prev.length;
    const span = Math.min(len, Math.max(24, Math.floor((p.el.clientWidth - 80) / 7.7)));
    p.graph.chart.timeScale().setVisibleLogicalRange({ from: len - span - 0.5, to: len + 2 });
    p.graph.chart.priceScale("right").applyOptions({ autoScale: true });
  }
  function dispose(p) {
    if (p.graph) p.graph.chart.remove();
    p.graph = null;
    p.el.querySelector(".ohlc").hidden = true;
  }
  function paint(p, data) {
    if (
      p.graph &&
      (p.graph.kind !== kind || p.graph.interval !== interval || (data && p.graph.d !== data.d))
    )
      dispose(p);
    const hint = p.el.querySelector(".chart-status");
    if (!data || data.interval !== interval || !data.bars.length) {
      hint.hidden = false;
      hint.textContent = disconnected
        ? "Disconnected"
        : data?.status === "delayed"
          ? "Chart delayed · retrying"
          : "Loading chart…";
      return;
    }
    if (!window.LightweightCharts) {
      hint.hidden = false;
      hint.textContent = "Chart library unavailable";
      return;
    }
    hint.hidden = true;
    if (!p.graph) p.graph = makeChart(p.el.querySelector(".plot"), p, data);
    const g = p.graph,
      bars = data.bars,
      last = bars.at(-1);
    const initial = !g.prev.length;
    const sameStart = !initial && bars.length === g.prev.length && bars[0][0] === g.prev[0][0];
    if (sameStart && !bars.slice(0, -1).some((a, i) => a.some((x, j) => x !== g.prev[i][j]))) {
      if (last.some((x, j) => x !== g.prev.at(-1)[j])) {
        g.series.update(barData(last));
        g.vol.update(barVolume(last));
      }
    } else if (
      !initial &&
      bars.length === g.prev.length &&
      bars[0][0] === g.prev[1]?.[0] &&
      last[0] > g.prev.at(-1)[0]
    ) {
      // The exchange finalized the old candle before starting the next one.
      for (const b of bars.slice(-2)) {
        g.series.update(barData(b));
        g.vol.update(barVolume(b));
      }
    } else {
      g.series.setData(bars.map(barData));
      g.vol.setData(bars.map(barVolume));
    }
    g.prev = bars;
    if (initial) frame(p);
  }
  function makePanel(c) {
    const el = document.createElement("article");
    el.className = "market-panel";
    el.dataset.symbol = c;
    el.setAttribute("aria-label", c + "/USDT chart");
    el.innerHTML = `<div class="panel-head">
        ${control("choose", "Change " + c + " coin", badge(c) + "<b>" + c + "<em> / USDT</em></b>" + glyph("down", 16), "choose" + (c.length > 7 ? " lengthy" : ""))}
        <div class="panel-tools">
          ${smallBtn("reset", "Reset " + c + " chart", "reset")}
          ${smallBtn("expand", "Expand " + c, "expand")}
          ${smallBtn("remove", "Remove " + c, "remove")}
        </div>
      </div>
      <div class="panel-quote"><strong>—</strong><span class="move"></span><small></small></div>
      <div class="panel-chart">
        <div class="plot"></div>
        <div class="chart-status">Loading chart…</div>
        <div class="ohlc" hidden></div>
      </div>
      <div class="panel-foot"><div class="setup"></div>
        ${control("tv", "Open " + c + " in TradingView", "TradingView" + glyph("external", 14), "tv-link")}
      </div>`;
    return { el, graph: null };
  }
  function paintPanel(c, p, data) {
    const show = p.el.querySelector(".panel-quote");
    const age = data?.time ? Math.max(0, Math.floor((latest.stamp - data.time) / 1000)) : null;
    const stale =
      disconnected || latest?.mode === "offline" || age === null || age > 15 || data?.status === "delayed";
    show.querySelector("strong").textContent = data?.price ? fmt(data.price, data.d) : "—";
    const change = show.querySelector(".move");
    change.textContent = data?.change != null ? (data.change > 0 ? "+" : "") + fmt(data.change) + "%" : "";
    change.className = "move " + (data?.change >= 0 ? "green" : "red");
    change.title = "24-hour price change";
    const caption = show.querySelector("small");
    caption.textContent =
      disconnected || latest?.mode === "offline"
        ? "Offline"
        : data?.status === "delayed"
          ? "Chart delayed"
          : age === null
            ? "Awaiting quote"
            : age > 15
              ? "Stale · " + (age > 60 ? Math.floor(age / 60) + "m" : age + "s")
              : "" + (age === 0 ? "Just now" : age + "s ago");
    caption.title = data?.time ? "Last quote · " + when(data.time) : "Waiting for a fresh price";
    p.el.classList.toggle("stale", stale);
    const pos = latest?.positions.find((a) => a.coin === c);
    const s = !disconnected && latest?.signals.find((a) => a.coin === c);
    const status = p.el.querySelector(".setup");
    const mark = (side) =>
      '<span class="' +
      (side === 1 ? "green" : "red") +
      '">' +
      (side === 1 ? "↗ LONG" : "↘ SHORT") +
      "</span>";
    const html = pos
      ? control(
          "position",
          "View " + c + " paper trade",
          mark(pos.side) + "Trade open" + glyph("right", 14),
          "status-link",
        )
      : s
        ? control(
            "setup",
            "View " + c + " signal",
            mark(s.side) + "View signal" + glyph("right", 14),
            "status-link",
          )
        : '<span class="neutral">' +
          (latest?.loading ? "Scanning…" : stale ? "Waiting for data" : "No signal") +
          "</span>";
    if (status._prev !== html) {
      status.innerHTML = html;
      status._prev = html;
    }
    const expand = p.el.querySelector('[data-b="expand"]');
    const label = (focus ? "Restore " : "Expand ") + c;
    if (expand.title !== label) {
      expand.innerHTML = glyph(focus ? "restore" : "expand");
      expand.title = label;
      expand.setAttribute("aria-label", label);
    }
    paint(p, data);
  }

  function render(data, offline) {
    latest = data;
    disconnected = offline || data?.mode === "offline";
    if (!active()) {
      if (mounted) {
        panels.forEach(dispose);
        panels.clear();
        $("#board").replaceChildren();
        mounted = false;
        focus = "";
      }
      return;
    }
    if (!mounted) mount();
    if (!coins && data?.total) {
      const picks = [data.signals[0]?.coin, data.positions[0]?.coin];
      coins = unique(["BTC", "ETH", ...picks, ...defaults]).slice(0, 4);
      save();
    }
    const codes = visible(),
      grid = $(".screen-grid");
    grid.dataset.cols = codes.length === 1 ? 1 : codes.length > 4 ? 3 : 2;
    grid.dataset.size = codes.length;
    grid.classList.toggle("dense", codes.length > 6);
    $("#board").classList.toggle("expanded", !!focus);
    for (const btn of document.querySelectorAll("#board .switchset button")) {
      btn.setAttribute(
        "aria-pressed",
        String(["tf-" + interval, kind, "layout-" + codes.length].includes(btn.dataset.b)),
      );
    }
    $(".addcoin").disabled = !coins || codes.length >= 9;
    $(".addcoin").title = codes.length >= 9 ? "Select a coin name to replace it" : "Add coin";
    for (const [c, p] of panels) {
      if (!codes.includes(c)) {
        dispose(p);
        p.el.remove();
        panels.delete(c);
      }
    }
    if (!codes.length) {
      if (!grid.querySelector(".board-empty"))
        grid.innerHTML = `<div class="empty board-empty"><h2>Choose a coin to start</h2><p>Compare up to nine Binance perpetuals.</p>${control("add", "Choose a coin", glyph("plus") + "Select coin", "primary")}</div>`;
      return;
    }
    grid.querySelector(".board-empty")?.remove();
    codes.forEach((c, i) => {
      if (!panels.has(c)) panels.set(c, makePanel(c));
      const p = panels.get(c);
      if (grid.children[i] !== p.el) grid.insertBefore(p.el, grid.children[i] || null);
      const a = data?.panels?.[c];
      if (a?.interval === interval) p.last = a;
      if (p.last?.interval !== interval) p.last = null;
      if (data?.panels && !a && data.total && !data.loading && data.mode !== "offline") {
        p.last = null;
      }
      paintPanel(c, p, p.last);
      if (
        !p.last &&
        data?.total &&
        data.panels &&
        data.panels[c] === undefined &&
        rows.length &&
        !rows.some((r) => r[0] === c)
      ) {
        p.el.querySelector(".chart-status").textContent = "Unavailable · select another coin";
      }
    });
  }

  function redraw(reset = true) {
    save();
    render(latest, offline);
    if (reset) requestAnimationFrame(() => panels.forEach(frame));
    refresh();
  }
  function layout(n) {
    const current = coins || visible();
    const all = unique([...current, ...reserve, ...defaults, ...rows.map((r) => r[0])]);
    coins = all.slice(0, n);
    reserve = all.slice(n, n + 9);
    focus = "";
    redraw();
  }
  function expand(c) {
    focus = focus ? "" : c;
    redraw();
    window.scrollTo(0, 0);
  }
  function choose(c) {
    if (!symbolMenu || !valid(c) || !rows.some((r) => r[0] === c)) return;
    const old = symbolMenu.replace;
    if (coins.includes(c)) {
      if (old && c !== old) {
        const i = coins.indexOf(c),
          j = coins.indexOf(old);
        [coins[i], coins[j]] = [coins[j], coins[i]];
        if (focus) focus = c;
      } else if (!old) {
        box.close();
        focus = c;
        redraw();
        window.scrollTo(0, 0);
        return;
      }
    } else if (old) {
      coins = coins.map((code) => (code === old ? c : code));
      reserve = unique([old, ...reserve])
        .filter((x) => !coins.includes(x))
        .slice(0, 9);
      if (focus) focus = c;
    } else if (coins.length < 9) {
      coins.push(c);
    }
    box.close();
    redraw(false);
    requestAnimationFrame(() => {
      const el = panels.get(c)?.el;
      if (!el) return;
      el.scrollIntoView({ block: "nearest", behavior: "smooth" });
      el.querySelector(".choose")?.focus({ preventScroll: true });
      el.classList.add("picked");
      setTimeout(() => el.classList.remove("picked"), 950);
    });
  }

  const aliases = {
    BTC: "bitcoin",
    ETH: "ethereum ether",
    SOL: "solana",
    DOGE: "dogecoin",
    XRP: "ripple",
    BNB: "binance",
    AVAX: "avalanche",
    LINK: "chainlink",
    SUI: "sui",
    ADA: "cardano",
    BCH: "bitcoin cash",
    TRX: "tron",
    LTC: "litecoin",
    XMR: "monero",
    TON: "toncoin",
    DOT: "polkadot",
    NEAR: "near protocol",
    XLM: "stellar",
    "1000SHIB": "shiba inu",
  };
  function results() {
    if (!box.open || !symbolMenu || !$("#lookup")) return;
    const q = $("#lookup")
      .value.trim()
      .toUpperCase()
      .replace(/[\s/\-]/gu, "")
      .replace(/^BINANCE:/, "")
      .replace(/\.P$/, "");
    const ranks = new Map(latest.signals.map((s, i) => [s.coin, i + 1]));
    let found = rows.filter(
      ([c]) =>
        (!symbolMenu.top || ranks.has(c)) &&
        (c.includes(q) ||
          c + "USDT" === q ||
          (aliases[c] || "").toUpperCase().replace(/\s/g, "").includes(q)),
    );
    if (q || symbolMenu.top) {
      const order = ([c]) =>
        q ? (c === q || c + "USDT" === q ? 0 : c.startsWith(q) ? 1 : 2) : ranks.get(c);
      found.sort((a, b) => order(a) - order(b));
    }
    const list = $("#coin-results");
    const old = symbolMenu.replace;
    $("#coin-count").textContent = found.length + " " + (found.length === 1 ? "coin" : "coins");
    if (!found.length) {
      list.innerHTML =
        '<p class="missing">' +
        (q
          ? "No matching coins. Try a different symbol."
          : symbolMenu.top
            ? "No signals qualify right now."
            : "Waiting for the market list…") +
        "</p>";
      return;
    }
    list.innerHTML = found
      .map(([c, d, px, ts]) => {
        const on = coins.includes(c),
          s = latest.signals.find((r) => r.coin === c);
        const tag = on
          ? old === c
            ? "Selected"
            : old
              ? "Swap"
              : "On screen"
          : s
            ? s.side === 1
              ? "Long"
              : "Short"
            : "";
        const fresh = px && latest.stamp - ts <= 15000 && !disconnected;
        return `<button data-pair="${c}" class="result" aria-label="Select ${c} USDT">
        ${badge(c)}<span class="pair">${c}<i>/USDT</i></span>
        ${tag ? '<small class="' + (!on && s ? (s.side === 1 ? "green" : "red") : "") + '">' + tag + "</small>" : ""}
        <span class="listprice">${fresh ? fmt(px, d) : "—"}</span>
        ${glyph(old === c ? "check" : "right", 15)}</button>`;
      })
      .join("");
    list.scrollTop = 0;
  }
  async function picker(replace = "") {
    if (!coins) return;
    const event = { replace, top: false };
    symbolMenu = event;
    modal(
      replace ? "Replace " + replace : "Add a coin",
      `
      <div class="findbar">
        ${glyph("search", 19)}
        <input id="lookup" type="search" autocomplete="off" spellcheck="false" aria-label="Search coins" placeholder="Search symbol or pair, e.g. BTC">
      </div>
      <div class="picker-row"><div class="switchset">
        <button data-filter="all" aria-pressed="true">All coins</button>
        <button data-filter="top" aria-pressed="false">Top signals</button>
      </div><small id="coin-count"></small></div>
      <div id="coin-results"><p class="missing">Loading coins…</p></div>`,
    );
    box.classList.add("picker");
    const input = $("#lookup");
    input.focus();
    input.addEventListener("input", results);
    box.querySelector(".picker-row").addEventListener("click", (e) => {
      const b = e.target.closest("[data-filter]");
      if (!b) return;
      event.top = b.dataset.filter === "top";
      box.querySelectorAll("[data-filter]").forEach((a) => a.setAttribute("aria-pressed", String(a === b)));
      input.value = "";
      results();
      input.focus();
    });
    $("#coin-results").addEventListener("click", (e) => {
      const b = e.target.closest("[data-pair]");
      if (b) choose(b.dataset.pair);
    });
    input.addEventListener("keydown", (e) => {
      if (e.isComposing) return;
      const b = $("[data-pair]");
      if (e.key === "ArrowDown" && b) {
        e.preventDefault();
        b.focus();
      }
      if (e.key === "Enter" && b) {
        e.preventDefault();
        choose(b.dataset.pair);
      }
    });
    $("#coin-results").addEventListener("keydown", (e) => {
      if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
      e.preventDefault();
      const b = e.target.closest("[data-pair]");
      if (!b) return;
      (e.key === "ArrowUp" ? b.previousElementSibling || input : b.nextElementSibling || b).focus();
    });
    try {
      const response = await fetch("/api/coins", { signal: AbortSignal.timeout(5000) });
      if (!response.ok) throw Error();
      const data = await response.json();
      if (symbolMenu !== event || !box.open) return;
      rows = data.coins.filter((r) => valid(r[0]));
      results();
    } catch {
      if (symbolMenu === event && $("#coin-results"))
        $("#coin-results").innerHTML =
          '<p class="missing">Market list unavailable. Close and try again.</p>';
    }
  }
  document.addEventListener("click", (e) => {
    const target = e.target.closest("[data-b]");
    if (!target || !active()) return;
    const cmd = target.dataset.b,
      c = target.closest("[data-symbol]")?.dataset.symbol;
    if (cmd === "add" || cmd === "choose") return picker(c);
    if (cmd.startsWith("tf-")) {
      interval = cmd.slice(3);
      return redraw();
    }
    if (cmd.startsWith("layout-")) return layout(Number(cmd.slice(7)));
    if (cmd === "area" || cmd === "candles") {
      kind = cmd;
      return redraw();
    }
    if (cmd === "back" || cmd === "expand") return expand(c);
    if (cmd === "reset") return frame(panels.get(c));
    if (cmd === "remove" && coins) {
      coins = coins.filter((x) => x !== c);
      reserve = unique([c, ...reserve]).slice(0, 9);
      focus = "";
      return redraw();
    }
    if (cmd === "tv") return openChart(c, interval);
    if (cmd === "position") {
      location.hash = "trades";
      return;
    }
    if (cmd === "setup") {
      if (!latest?.signals.some((s) => s.coin === c)) {
        toast("This signal has expired.");
        return;
      }
      selected = c;
      location.hash = "signals";
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && active() && focus && !box.open) expand(focus);
  });
  document.querySelector("dialog").addEventListener("close", () => {
    symbolMenu = null;
  });
  function help() {
    modal(
      "Multi-view",
      `<div class="copytext">
      <p>Click a symbol to choose another coin. Use Add coin to watch up to nine, or pick a layout. Your coins and chart settings are saved in this browser.</p>
      <p>Each chart shows Binance USDT perpetual candles and volume. Chart times are UTC. The percentage beside the price is the 24-hour change.</p>
      <p>Use the expand button for a larger chart. Drag to browse history and use the circular arrow to reset the view.</p>
      <p>Only a ranked setup gets a View signal button. Chart choices never change the hourly signal rules or the auto-trade pool.</p>
      <p>Pulse paper trades stay in Pulse. There is no connection to a funded account.</p>
      </div>`,
    );
  }
  return { active, render, query, help };
})();
