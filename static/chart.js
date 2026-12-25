let chart = null, candles = null, svSMA = null, svSMA50 = null, svEMA = null,
    svBBM = null, svBBU = null, svBBL = null, svVOL = null, svOI = null;
let rsiChart = null, svRSI = null;
let macdChart = null, svMACD = null, svSIG = null, svM = null;
let adxChart = null, svADX = null, svDIP = null, svDIN = null;
let rsiLines = [];
let RSI_N = 14, ADX_N = 14, MACD_F = 12, MACD_S = 26, MACD_G = 9;
try {
  const sv = JSON.parse(localStorage.getItem('minit_inds') || '{}');
  if (sv.RSI_N)  RSI_N = sv.RSI_N;
  if (sv.ADX_N)  ADX_N = sv.ADX_N;
  if (sv.MACD_F) MACD_F = sv.MACD_F;
  if (sv.MACD_S) MACD_S = sv.MACD_S;
  if (sv.MACD_G) MACD_G = sv.MACD_G;
} catch (e) {}
let lastKey = "";
let drawMode = null;
let segStart = null;
let preview = null;
let timeOf = null;
let hasOIflag = false;
let syncingRange = false, syncingCross = false;

const mapClose = new Map(), mapRSI = new Map(), mapMACD = new Map(), mapADX = new Map();

function ema(vals, n) {
  const k = 2 / (n + 1); let prev = null;
  return vals.map(v => { prev = prev === null ? v : v * k + prev * (1 - k); return prev; });
}
function padTo(arr, T, data) {
  if (!arr.length || !data.length) return arr;
  const first = arr[0].time;
  const out = [];
  for (const d of data) { if (T(d) === first) break; out.push({ time: T(d) }); }
  return out.concat(arr);
}
function rsiVals(data, n) {
  const out = [];
  if (data.length < n + 1) return out;
  for (let i = n; i < data.length; i++) {
    let g = 0, l = 0;
    for (let j = i - n + 1; j <= i; j++) {
      const d = data[j].c - data[j - 1].c;
      if (d > 0) g += d; else l -= d;
    }
    out.push({ time: timeOf(data[i]), value: l === 0 ? 100 : 100 - 100 / (1 + g / l) });
  }
  return out;
}
function adxVals(data, n) {
  if (data.length < 2 * n + 2) return [[], [], []];
  const pdm = [], ndm = [], tr = [];
  for (let i = 1; i < data.length; i++) {
    const up = data[i].h - data[i - 1].h;
    const dn = data[i - 1].l - data[i].l;
    pdm.push(up > dn && up > 0 ? up : 0);
    ndm.push(dn > up && dn > 0 ? dn : 0);
    tr.push(Math.max(data[i].h - data[i].l,
      Math.abs(data[i].h - data[i - 1].c), Math.abs(data[i].l - data[i - 1].c)));
  }
  let sP = 0, sN = 0, sT = 0;
  for (let i = 0; i < n; i++) { sP += pdm[i]; sN += ndm[i]; sT += tr[i]; }
  const res = [], resP = [], resN = [];
  for (let i = n; i < tr.length; i++) {
    sP = sP - sP / n + pdm[i];
    sN = sN - sN / n + ndm[i];
    sT = sT - sT / n + tr[i];
    const diP = 100 * sP / sT, diN = 100 * sN / sT;
    res.push({ i: i + 1, v: 100 * Math.abs(diP - diN) / ((diP + diN) || 1) });
    resP.push({ i: i + 1, v: diP });
    resN.push({ i: i + 1, v: diN });
  }
  if (res.length < n) return [[], [], []];
  let a = 0;
  for (let k = 0; k < n; k++) a += res[k].v;
  a /= n;
  const adx = [{ i: res[n - 1].i, v: a }];
  for (let k = n; k < res.length; k++) {
    a = (a * (n - 1) + res[k].v) / n;
    adx.push({ i: res[k].i, v: a });
  }
  return [adx, resP, resN];
}

function panelOpts(intraday) {
  return {
    autoSize: true,
    layout: { background: { color: '#131722' }, textColor: '#d1d4dc', fontSize: 12 },
    grid: { vertLines: { color: '#1f2733' }, horzLines: { color: '#1f2733' } },
    timeScale: { visible: false, borderColor: '#2a2e39', timeVisible: intraday,
                 secondsVisible: false, rightOffset: 5, barSpacing: 8 },
    rightPriceScale: { borderColor: '#2a2e39' },
    crosshair: { mode: 0,
      vertLine: { width: 1, color: '#758696', style: 3, labelBackgroundColor: '#2a2e39' },
      horzLine: { width: 1, color: '#758696', style: 3, labelBackgroundColor: '#2a2e39' } },
  };
}

function makeChart(intraday) {
  if (chart) chart.remove();
  [rsiChart, macdChart, adxChart].forEach(c => { if (c) c.remove(); });
  rsiChart = macdChart = adxChart = null;
  rsiLines = [];
  timeOf = d => {
    if (intraday) return d.t;
    if (d.d) return d.d;
    const dt = new Date(d.t * 1000);
    return { year: dt.getUTCFullYear(), month: dt.getUTCMonth() + 1, day: dt.getUTCDate() };
  };

  chart = LightweightCharts.createChart(el('panMain'), {
    autoSize: true,
    layout: { background: { color: '#131722' }, textColor: '#d1d4dc', fontSize: 12 },
    grid: { vertLines: { color: '#1f2733' }, horzLines: { color: '#1f2733' } },
    timeScale: { borderColor: '#2a2e39', timeVisible: intraday, secondsVisible: false,
                 rightOffset: 5, barSpacing: 8 },
    rightPriceScale: { borderColor: '#2a2e39', scaleMargins: { top: 0.1, bottom: 0.25 } },
    crosshair: { mode: 0,
      vertLine: { width: 1, color: '#758696', style: 3, labelBackgroundColor: '#2a2e39' },
      horzLine: { width: 1, color: '#758696', style: 3, labelBackgroundColor: '#2a2e39' } },
  });
  chart._T = timeOf;
  candles = chart.addCandlestickSeries({
    upColor: '#26a69a', downColor: '#ef5350', borderVisible: false,
    wickUpColor: '#26a69a', wickDownColor: '#ef5350',
  });
  svVOL = chart.addHistogramSeries({ priceScaleId: 'vol', priceFormat: { type: 'volume' } });
  chart.priceScale('vol').applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
  svOI = chart.addLineSeries({ priceScaleId: 'oi', color: '#e0a800', lineWidth: 1 });
  chart.priceScale('oi').applyOptions({ scaleMargins: { top: 0.08, bottom: 0.62 } });
  svSMA = chart.addLineSeries({ color: '#5b9bd5', lineWidth: 2 });
  svSMA50 = chart.addLineSeries({ color: '#ff9f43', lineWidth: 1 });
  svEMA = chart.addLineSeries({ color: '#e91e63', lineWidth: 1 });
  svBBM = chart.addLineSeries({ color: '#4a5568', lineWidth: 1, lineStyle: 2 });
  svBBU = chart.addLineSeries({ color: '#4a5568', lineWidth: 1 });
  svBBL = chart.addLineSeries({ color: '#4a5568', lineWidth: 1 });

  rsiChart = LightweightCharts.createChart(el('panRSI'), panelOpts(intraday));
  rsiChart.priceScale('right').applyOptions({ scaleMargins: { top: 0.12, bottom: 0.12 } });
  svRSI = rsiChart.addLineSeries({ color: '#b48ce0', lineWidth: 1 });

  macdChart = LightweightCharts.createChart(el('panMACD'), panelOpts(intraday));
  macdChart.priceScale('right').applyOptions({ scaleMargins: { top: 0.15, bottom: 0.15 } });
  svM = macdChart.addHistogramSeries({});
  svMACD = macdChart.addLineSeries({ color: '#4aa3ff', lineWidth: 1 });
  svSIG = macdChart.addLineSeries({ color: '#e0a800', lineWidth: 1 });

  adxChart = LightweightCharts.createChart(el('panADX'), panelOpts(intraday));
  adxChart.priceScale('right').applyOptions({ scaleMargins: { top: 0.15, bottom: 0.15 } });
  svADX = adxChart.addLineSeries({ color: '#00d2d3', lineWidth: 1 });
  svDIP = adxChart.addLineSeries({ color: '#26a69a', lineWidth: 1 });
  svDIN = adxChart.addLineSeries({ color: '#ef5350', lineWidth: 1 });

  const charts = [chart, rsiChart, macdChart, adxChart];
  const table = [[chart, candles, mapClose], [rsiChart, svRSI, mapRSI],
                 [macdChart, svMACD, mapMACD], [adxChart, svADX, mapADX]];

  function syncCross(src, param) {
    if (syncingCross) return;
    syncingCross = true;
    const t = param && param.time;
    table.forEach(([c, s, m]) => {
      if (!c || c === src) return;
      if (t === undefined) { c.clearCrosshairPosition(); return; }
      const v = m.get(t);
      if (v === undefined) c.clearCrosshairPosition();
      else c.setCrosshairPosition(v, t, s);
    });
    syncingCross = false;
  }

  charts.forEach(c => {
      c.timeScale().subscribeVisibleLogicalRangeChange(() => {
      if (syncingRange) return;
      const r = c.timeScale().getVisibleLogicalRange();
      if (!r) return;
      syncingRange = true;
      charts.forEach(o => { if (o !== c) try { o.timeScale().setVisibleLogicalRange(r); } catch (e) {} });
      syncingRange = false;
      if (c === chart) redrawOv();
    });
    c.subscribeCrosshairMove(param => {
      if (c === chart) {
        if (drawMode === 's' && segStart && param.point) {
          const t = param.time !== undefined ? param.time : chart.timeScale().coordinateToTime(param.point.x);
          const p = candles.coordinateToPrice(param.point.y);
          if (t !== null && p !== null && !isNaN(p))
            preview = { t1: segStart.t, p1: segStart.p, t2: t, p2: p };
        } else preview = null;
        redrawOv();
      }
      syncCross(c, param);
    });
  });

  let dx = 0, dy = 0, dragged = false;
  const box = el('panMain');
  box.onmousedown = e => { dx = e.clientX; dy = e.clientY; dragged = false; };
  box.onmouseup = e => { dragged = Math.hypot(e.clientX - dx, e.clientY - dy) > 5; };

  chart.subscribeClick(param => {
    if (!param.point || dragged) return;
    const price = candles.coordinateToPrice(param.point.y);
    if (drawMode === 'h') {
      if (price === null || isNaN(price)) return;
      const arr = getHL(); arr.push(Math.round(price * 10000) / 10000);
      saveArr(hlKey(), arr); redrawOv(); return;
    }
    if (drawMode === 'v') {
      const t = param.time !== undefined ? param.time : chart.timeScale().coordinateToTime(param.point.x);
      if (t === null) return;
      const arr = getVL(); arr.push(t); saveArr(vlKey(), arr); redrawOv(); return;
    }
    if (drawMode === 's') {
      const t = param.time !== undefined ? param.time : chart.timeScale().coordinateToTime(param.point.x);
      if (t === null || price === null || isNaN(price)) return;
      if (!segStart) { segStart = { t: t, p: Math.round(price * 10000) / 10000 }; }
      else {
        const arr = getSegs();
        arr.push({ t1: segStart.t, p1: segStart.p, t2: t, p2: Math.round(price * 10000) / 10000 });
        saveArr(segKey(), arr); segStart = null; preview = null; redrawOv();
      }
      return;
    }
    let best = null, bestD = 6;
    getSegs().forEach((s, i) => {
      const d = distSeg(param.point.x, param.point.y, s);
      if (d < bestD) { bestD = d; best = { type: 's', i: i }; }
    });
    getHL().forEach((p, i) => {
      const y = candles.priceToCoordinate(p);
      if (y !== null && Math.abs(y - param.point.y) < 5 && bestD > Math.abs(y - param.point.y)) {
        bestD = Math.abs(y - param.point.y); best = { type: 'h', i: i };
      }
    });
    getVL().forEach((t, i) => {
      const x = chart.timeScale().timeToCoordinate(t);
      if (x !== null && Math.abs(x - param.point.x) < 5 && bestD > Math.abs(x - param.point.x)) {
        bestD = Math.abs(x - param.point.x); best = { type: 'v', i: i };
      }
    });
    if (best) openProps(best); else closeProps();
  });

  window.addEventListener('resize', () => redrawOv());
}

function fitAll() {
  const charts = [chart, rsiChart, macdChart, adxChart].filter(Boolean);
  charts.forEach(c => c.timeScale().fitContent());
  if (!chart) return;
  const r = chart.timeScale().getVisibleLogicalRange();
  if (!r) return;
  charts.forEach(c => {
    if (c === chart) return;
    try { c.timeScale().setVisibleLogicalRange(r); } catch (e) {}
  });
}

function updateSeries(data) {
  if (!chart) return;
  const T = timeOf;
  const seen = new Set();
  data = data
    .filter(d => { const t = T(d); if (t === undefined || t === null) return false;
                   if (seen.has(t)) return false; seen.add(t); return true; })
    .sort((a, b) => T(a) - T(b));
  mapClose.clear(); mapRSI.clear(); mapMACD.clear(); mapADX.clear();
  data.forEach(d => mapClose.set(T(d), d.c));
  candles.setData(data.map(d => ({ time: T(d), open: d.o, high: d.h, low: d.l, close: d.c })));
  svVOL.setData(data.map(d => ({ time: T(d), value: d.v,
    color: d.c >= d.o ? 'rgba(38,166,154,0.4)' : 'rgba(239,83,80,0.4)' })));
  hasOIflag = data.some(d => d.oi > 0);
  svOI.setData(data.map(d => ({ time: T(d), value: d.oi })));
  const period = data.length >= 20 ? 20 : Math.max(3, Math.floor(data.length / 2));
  el('lblSMA').textContent = 'SMA ' + period;
  const sma = [];
  for (let i = period - 1; i < data.length; i++) {
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += data[j].c;
    sma.push({ time: T(data[i]), value: sum / period });
  }
  svSMA.setData(sma);
  if (data.length >= 50) {
    const s50 = [];
    let s = 0;
    for (let i = 0; i < data.length; i++) {
      s += data[i].c;
      if (i >= 50) s -= data[i - 50].c;
      if (i >= 49) s50.push({ time: T(data[i]), value: s / 50 });
    }
    svSMA50.setData(s50);
  } else svSMA50.setData([]);
  const e20 = ema(data.map(d => d.c), 20);
  svEMA.setData(e20.slice(19).map((v, i) => ({ time: T(data[i + 19]), value: v })));
  {
    const mb = [], ub = [], lb = [];
    for (let i = 19; i < data.length; i++) {
      let sum = 0;
      for (let j = i - 19; j <= i; j++) sum += data[j].c;
      const mid = sum / 20;
      let v = 0;
      for (let j = i - 19; j <= i; j++) v += (data[j].c - mid) * (data[j].c - mid);
      const sd = Math.sqrt(v / 20);
      mb.push({ time: T(data[i]), value: mid });
      ub.push({ time: T(data[i]), value: mid + 2 * sd });
      lb.push({ time: T(data[i]), value: mid - 2 * sd });
    }
    svBBM.setData(mb); svBBU.setData(ub); svBBL.setData(lb);
  }
  const [ax, dpx, dnx] = adxVals(data, 14);
  ax.forEach(r => mapADX.set(T(data[r.i]), r.v));
  svADX.setData(padTo(ax.map(r => ({ time: T(data[r.i]), value: r.v })), T, data));
  svDIP.setData(padTo(dpx.map(r => ({ time: T(data[r.i]), value: r.v })), T, data));
  svDIN.setData(padTo(dnx.map(r => ({ time: T(data[r.i]), value: r.v })), T, data));
  const rs = rsiVals(data, 14);
  rs.forEach(r => mapRSI.set(r.time, r.value));
  svRSI.setData(padTo(rs, T, data));
  rsiLines.forEach(l => svRSI.removePriceLine(l));
  rsiLines = [];
  if (rs.length) {
    rsiLines.push(svRSI.createPriceLine({ price: 70, color: '#6b7280', lineWidth: 1, lineStyle: 3, axisLabelVisible: false, title: '' }));
    rsiLines.push(svRSI.createPriceLine({ price: 30, color: '#6b7280', lineWidth: 1, lineStyle: 3, axisLabelVisible: false, title: '' }));
  }
  if (data.length >= 35) {
    const closes = data.map(d => d.c);
    const e12 = ema(closes, 12), e26 = ema(closes, 26);
    const macd = closes.map((_, i) => ({ t: T(data[i]), v: e12[i] - e26[i] }));
    const sig = ema(macd.slice(25).map(x => x.v), 9);
    const md = macd.slice(25);
    svMACD.setData(padTo(md.map((x, i) => ({ time: x.t, value: x.v })), T, data));
    svSIG.setData(padTo(md.map((x, i) => ({ time: x.t, value: sig[i] })), T, data));
    svM.setData(padTo(md.map((x, i) => ({ time: x.t, value: x.v - sig[i],
      color: x.v - sig[i] >= 0 ? 'rgba(38,166,154,0.5)' : 'rgba(239,83,80,0.5)' })), T, data));
    md.forEach(x => mapMACD.set(x.t, x.v));
    setChipVal('valMACD', md[md.length - 1].v.toFixed(3));
  }
  redrawOv(); applyChecks();
  if (typeof rs !== 'undefined' && rs.length) setChipVal('valRSI', rs[rs.length - 1].value.toFixed(2));
  if (typeof ax !== 'undefined' && ax.length) setChipVal('valADX', ax[ax.length - 1].v.toFixed(1));
}
if (typeof layoutTimeAxis === 'function') layoutTimeAxis();


