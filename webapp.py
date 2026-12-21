# ============================================================================
# МиниТ — Мини-Терминал_v01 (Flask + Lightweight Charts v5)
# Copyright (c) 2026 МиниТ. Все права защищены.
# Контакт для предложений и вопросов: ajndrey@yandex.ru
# Поддержать проект (донаты): https://yoomoney.ru/to/41001504578880
# Лицензия: проприетарная, см. LICENSE в корне репозитория.
# Любое копирование, изменение и распространение кода без письменного
# разрешения автора запрещены.
# ============================================================================
from flask import Flask, send_from_directory, jsonify, request, redirect
import calendar, csv, glob, json, os, subprocess
from collections import OrderedDict
from datetime import datetime

TRADING = os.path.expanduser("~/trading")
DATA = os.path.expanduser("~/trading/data")
CHARTS = os.path.expanduser("~/trading/charts")
app = Flask(__name__)

INSTRUMENTS = {
    "rgbif": {"label": "RGBIF — фьючерс", "folder": "rgbif_daily", "kind": "moex_csv",
              "timeframes": [["D", "день"]]},
    "ofz26238": {"label": "ОФЗ 26238 — фьючерс", "folder": "ofz26238_1min", "kind": "finam_txt",
                 "timeframes": [["1", "1 мин"], ["5", "5 мин"], ["15", "15 мин"], ["60", "1 час"]]},
}

def newest(folder, pattern):
    files = sorted(glob.glob(os.path.join(DATA, folder, pattern)), key=os.path.getmtime)
    return files[-1] if files else None

def read_text(path):
    try:
        return open(path, encoding="utf-8").read()
    except UnicodeDecodeError:
        return open(path, encoding="cp1251").read()

def to_int(s):
    s = (s or "").replace(" ", "").replace("\xa0", "").strip()
    try:
        return int(float(s))
    except ValueError:
        return 0

def to_float(s):
    s = (s or "").replace(" ", "").replace("\xa0", "").replace(",", ".").strip()
    try:
        return float(s)
    except ValueError:
        return 0.0

def parse_moex_csv(path):
    lines = read_text(path).splitlines()
    idx = next((i for i, l in enumerate(lines) if l.startswith("TRADEDATE")), None)
    if idx is None:
        return []
    rows = []
    for r in csv.DictReader(lines[idx:]):
        t = datetime.strptime(r["TRADEDATE"].strip(), "%d.%m.%Y")
        rows.append({"t": calendar.timegm(t.timetuple()), "d": t.strftime("%Y-%m-%d"),
                     "o": to_float(r.get("OPEN")), "h": to_float(r.get("HIGH")),
                     "l": to_float(r.get("LOW")), "c": to_float(r.get("CLOSE")),
                     "v": to_int(r.get("VOLUME")), "oi": to_int(r.get("OPENPOSITION"))})
    return rows

def parse_finam_txt(path):
    rows = []
    for line in read_text(path).splitlines():
        p = [x.strip() for x in line.split(";")]
        if len(p) < 9 or p[0].startswith("<"):
            continue
        try:
            t = datetime.strptime(p[2] + p[3], "%Y%m%d%H%M%S")
            o, h, l, c = float(p[4]), float(p[5]), float(p[6]), float(p[7])
        except ValueError:
            continue
        rows.append({"t": calendar.timegm(t.timetuple()), "d": "",
                     "o": o, "h": h, "l": l, "c": c,
                     "v": to_int(p[8]), "oi": to_int(p[9]) if len(p) > 9 else 0})
    return rows

def resample(rows, minutes):
    step = minutes * 60
    out = OrderedDict()
    for r in rows:
        bucket = r["t"] - r["t"] % step
        b = out.get(bucket)
        if b is None:
            out[bucket] = {"t": bucket, "d": "", "o": r["o"], "h": r["h"],
                           "l": r["l"], "c": r["c"], "v": r["v"], "oi": r["oi"]}
        else:
            b["h"] = max(b["h"], r["h"])
            b["l"] = min(b["l"], r["l"])
            b["c"] = r["c"]
            b["v"] += r["v"]
            b["oi"] = r["oi"]
    return list(out.values())

@app.route("/api/quotes")
def api_quotes():
    inst = request.args.get("inst", "rgbif")
    tf = request.args.get("tf", "D")
    cfg = INSTRUMENTS.get(inst)
    if not cfg:
        return jsonify([])
    path = newest(cfg["folder"], "*.csv" if cfg["kind"] == "moex_csv" else "*.txt")
    if not path:
        return jsonify([])
    rows = parse_moex_csv(path) if cfg["kind"] == "moex_csv" else parse_finam_txt(path)
    if tf != "D" and tf != "1":
        rows = resample(rows, int(tf))
    return jsonify(rows)

PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Мини-терминал</title>
<script src="/static/lightweight-charts.js"></script>
<style>
  body { background:#1e222d; color:#c5c9d3; font-family:sans-serif; margin:0; padding:12px 16px; }
  h1 { font-size:18px; font-weight:normal; margin:2px 0 10px; }
  .bar { display:flex; gap:10px; align-items:center; margin-bottom:8px; flex-wrap:wrap; }
  .sel { background:#2a2e39; color:#c5c9d3; border:1px solid #3a3f4b;
         padding:5px 8px; border-radius:4px; font-size:14px; }
  .btn { background:#2a4d69; color:#e8eaf0; border:1px solid #3a6d8f;
         padding:6px 14px; border-radius:4px; font-size:14px; cursor:pointer; }
  .btn:hover { background:#3a6d8f; }
  .btn.on { background:#7a5c2a; border-color:#b3873d; }
  .btn.right { margin-left:auto; }
  .btn.small { background:#2a2e39; border-color:#3a3f4b; }
  .ind { display:flex; gap:16px; align-items:center; font-size:14px; margin-bottom:6px; }
  .ind label { cursor:pointer; user-select:none; }
  .note { color:#8a90a0; font-size:13px; margin-bottom:6px; }
  #live { width:100%; position:relative; }
  #ov { position:absolute; left:0; top:0; width:100%; height:100%; z-index:10; pointer-events:none; }

  #props { display:none; gap:8px; align-items:center; flex-wrap:wrap;
           background:#262b36; border:1px solid #3a3f4b; border-radius:4px;
           padding:8px; margin-bottom:8px; font-size:13px; }
  #props input { width:110px; background:#1e222d; color:#c5c9d3;
                 border:1px solid #3a3f4b; border-radius:3px; padding:3px 6px; }
</style>
</head>
<body>
<h1>МиниТ <span class="lbl">живые графики · бета</span></h1>
<div class="bar">
  <select id="instSel" class="sel"></select>
  <select id="tfSel" class="sel"></select>
  <div class="inddrop">
    <button class="indbtn" id="wlBtn">Инструменты ▾</button>
    <div class="indpanel" id="wlPanel"></div>
  </div>
  <div class="inddrop">
    <button class="indbtn" id="indBtn">Индикаторы ▾</button>
    <div class="indpanel" id="indPanel">
      <label><input type="checkbox" id="ckSMA" checked> <span id="lblSMA">SMA</span></label>
      <label><input type="checkbox" id="ckSMA50"> SMA 50</label>
      <label><input type="checkbox" id="ckEMA"> EMA 20</label>
      <label><input type="checkbox" id="ckBB"> Bollinger (20,2)</label>
      <label><input type="checkbox" id="ckVOL" checked> Объём</label>
      <label><input type="checkbox" id="ckOI"> OI</label>
      <label><input type="checkbox" id="ckRSI"> RSI</label>
      <label><input type="checkbox" id="ckMACD"> MACD</label>
      <label><input type="checkbox" id="ckADX"> ADX</label>
      <label><input type="checkbox" id="ckPANE" checked> Панели</label>
    </div>
  </div>
  <button class="btn" onclick="load(true)">Обновить</button>
  <button class="btn" id="btnH" onclick="setMode('h')">Горизонталь</button>
  <button class="btn" id="btnS" onclick="setMode('s')">Отрезок</button>
  <button class="btn" onclick="clearAll()">Стереть</button>
  <button class="btn" onclick="resetCuts()">Сброс</button>
  <a class="btn" href="https://yoomoney.ru/to/41001504578880" target="_blank">Поддержать проект 💛</a><button class="btn right" onclick="location.href='/rebuild'">PNG</button>
</div>
<style>
  .inddrop { position: relative; display: inline-block; }
  .indbtn { background: #1f2733; color: #d1d4dc; border: 1px solid #2a2e39; padding: 6px 14px; border-radius: 6px; cursor: pointer; font-size: 13px; }
  .indpanel { display: none; position: absolute; top: 100%; left: 0; z-index: 50; background: #131722; border: 1px solid #2a2e39; border-radius: 6px; padding: 8px 12px; min-width: 180px; box-shadow: 0 8px 24px rgba(0,0,0,.5); }
  .indpanel.open { display: block; }
  .indpanel label { display: block; padding: 4px 0; color: #d1d4dc; font-size: 13px; white-space: nowrap; cursor: pointer; }
</style>

<style>



  .wl-item { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 5px 8px; color: #d1d4dc; font-size: 13px; cursor: pointer; border-radius: 4px; white-space: nowrap; width: 100%; box-sizing: border-box; }
  .wl-item:hover { background: #1f2733; }
  .wl-item.active { background: #2c3e50; color: #fff; }
  .wl-row { display: flex; align-items: center; gap: 6px; }
  .wl-name { white-space: nowrap; }
  .wl-tfs { display: flex; gap: 2px; flex-shrink: 0; }
  .wl-tf { background: #1f2733; color: #a5b0c0; border: 1px solid #2a2e39; border-radius: 3px; font-size: 10px; padding: 1px 4px; cursor: pointer; }
  .wl-tf:hover { background: #2a2e39; color: #fff; }
</style>
<div id="props">
  <span>Линия:</span>
  цена 1 <input id="inP1">
  <span id="spP2">цена 2 <input id="inP2"></span>
  <span id="spT1">время 1 <input id="inT1"></span>
  <span id="spT2">время 2 <input id="inT2"></span>
  <button class="btn small" onclick="applyProps()">Применить</button>
  <button class="btn small" onclick="delSel()">Удалить линию</button>
  <button class="btn small" onclick="closeProps()">Отмена</button>
</div>
<div class="note">мышь — движение и зум; «Горизонталь» — щелчок ставит уровень; «Отрезок» — два щелчка;
границы панелей тянуться мышкой за разделительную линию (курсор ↑↓)</div>
<div id="live"><canvas id="ov"></canvas></div>
<script>
const INSTRUMENTS = {inst_json};
let chart = null, candles = null, svSMA = null, svVOL = null, svOI = null;
let svRSI = null, svM = null, svMACD = null, svSIG = null;
let lastKey = "";
let drawMode = null;
let segStart = null;
let preview = null;
let selObj = null;

let cuts = [0.48, 0.65, 0.78, 0.89];
try {
  const c = JSON.parse(localStorage.getItem('cuts') || 'null');
  if (Array.isArray(c) && c.length === 4) cuts = c;
} catch (e) {}
function saveCuts() { localStorage.setItem('cuts', JSON.stringify(cuts)); }
function resetCuts() { cuts = [0.48, 0.65, 0.78, 0.89]; saveCuts(); applyCuts(); redrawOv(); }
function applyCuts() {
  if (!chart) return;
  chart.priceScale('right').applyOptions({ scaleMargins: { top: 0.05, bottom: 1 - cuts[0] } });
  svM.priceScale().applyOptions({ scaleMargins: { top: cuts[0], bottom: 1 - cuts[1] } });
  svRSI.priceScale().applyOptions({ scaleMargins: { top: cuts[1], bottom: 1 - cuts[2] } });
  svVOL.priceScale().applyOptions({ scaleMargins: { top: cuts[2], bottom: 1 - cuts[3] } });
  svOI.priceScale().applyOptions({ scaleMargins: { top: cuts[3], bottom: 0.02 } });
}

function el(id) { return document.getElementById(id); }
function sel(key, def) { const v = localStorage.getItem(key); return v === null ? def : v; }

function fillInst() {
  const cur = sel('inst', 'rgbif');
  el('instSel').innerHTML = Object.keys(INSTRUMENTS).map(k =>
    '<option value="' + k + '"' + (k === cur ? ' selected' : '') + '>' +
    INSTRUMENTS[k].label + '</option>').join('');
}
function fillTf() {
  const tfs = INSTRUMENTS[el('instSel').value].timeframes;
  const want = sel('tf', tfs[0][0]);
  const use = tfs.some(x => x[0] === want) ? want : tfs[0][0];
  el('tfSel').innerHTML = tfs.map(x =>
    '<option value="' + x[0] + '"' + (x[0] === use ? ' selected' : '') + '>' + x[1] + '</option>').join('');
}

function setMode(m) {
  drawMode = (drawMode === m) ? null : m;
  segStart = null; preview = null; closeProps();
  el('btnH').textContent = 'Горизонталь';
  el('btnS').textContent = 'Отрезок';
  el('btnH').classList.toggle('on', drawMode === 'h');
  el('btnS').classList.toggle('on', drawMode === 's');
}
function clearAll() {
  saveArr(hlKey(), []); saveArr(segKey(), []);
  redrawHL(); redrawOv();
}

function hlKey() { return 'hl_' + el('instSel').value + '|' + el('tfSel').value; }
function segKey() { return 'seg_' + el('instSel').value + '|' + el('tfSel').value; }
function getArr(k) {
  try { return JSON.parse(localStorage.getItem(k) || '[]'); } catch (e) { return []; }
}
function getHL() {
  let a = getArr(hlKey());
  if (!a.length) {
    const old = getArr('lines_' + el('instSel').value + '|' + el('tfSel').value);
    if (old.length) { saveArr(hlKey(), old); a = old; }
  }
  return a;
}
function getSegs() { return getArr(segKey()); }
function saveArr(k, a) { localStorage.setItem(k, JSON.stringify(a)); }

function fmtTime(t) {
  if (typeof t === 'string') return t;
  const d = new Date(t * 1000);
  const p = n => (n < 10 ? '0' : '') + n;
  return d.getUTCFullYear() + '-' + p(d.getUTCMonth() + 1) + '-' + p(d.getUTCDate()) +
         ' ' + p(d.getUTCHours()) + ':' + p(d.getUTCMinutes());
}
function parseTime(str) {
  str = (str || '').trim();
  let m = str.match(/^(\\d{4})-(\\d{2})-(\\d{2})[ T]?(\\d{2}):(\\d{2})?$/);
  if (!m) m = str.match(/^(\\d{2})\\.(\\d{2})\\.(\\d{4})[ T]?(\\d{2}):(\\d{2})?$/);
  if (!m) return null;
  let y, mo, d, hh = 0, mm = 0;
  if (m.length === 6) { y = +m[1]; mo = +m[2]; d = +m[3]; hh = +(m[4] || 0); mm = +(m[5] || 0); }
  else { d = +m[1]; mo = +m[2]; y = +m[3]; hh = +(m[4] || 0); mm = +(m[5] || 0); }
  const epoch = Date.UTC(y, mo - 1, d, hh, mm) / 1000;
  if (isNaN(epoch)) return null;
  return el('tfSel').value === 'D'
    ? y + '-' + (mo < 10 ? '0' : '') + mo + '-' + (d < 10 ? '0' : '') + d
    : epoch;
}

function redrawHL() {
  if (!candles) return;
  (candles._pl || []).forEach(l => candles.removePriceLine(l));
  candles._pl = getHL().map((p, i) => candles.createPriceLine({
    price: p, color: i === (selObj && selObj.type === 'h' ? selObj.i : -1) ? '#ffffff' : '#f0b429',
    lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: '',
  }));
}
function distSeg(x, y, s) {
  const ts = chart.timeScale();
  const x1 = ts.timeToCoordinate(s.t1), x2 = ts.timeToCoordinate(s.t2);
  const y1 = candles.priceToCoordinate(s.p1), y2 = candles.priceToCoordinate(s.p2);
  if (x1 === null || x2 === null || y1 === null || y2 === null) return Infinity;
  const dx = x2 - x1, dy = y2 - y1;
  const len2 = dx * dx + dy * dy;
  let t = len2 ? ((x - x1) * dx + (y - y1) * dy) / len2 : 0;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(x - (x1 + t * dx), y - (y1 + t * dy));
}
function redrawOv() {
  const cv = el('ov'), ctx = cv.getContext('2d');
  if (cv.width !== cv.clientWidth || cv.height !== cv.clientHeight) {
    cv.width = cv.clientWidth; cv.height = cv.clientHeight;
  }
  ctx.clearRect(0, 0, cv.width, cv.height);
  if (!chart || !candles) return;
  if (el('ckPANE').checked) {
    const H = cv.height;
    cuts.forEach(c => {
      const y = H * c;
      ctx.strokeStyle = '#3a4150'; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(cv.width, y); ctx.stroke();
    });
  }
  const ts = chart.timeScale();
  ctx.lineWidth = 2;
  getSegs().forEach((s, i) => drawSegLine(ctx, ts, s,
    i === (selObj && selObj.type === 's' ? selObj.i : -1) ? '#ffffff' : '#f0b429', false));
  if (preview) drawSegLine(ctx, ts, preview, '#ffffff', true);
  if (segStart) {
  const mx = ts.timeToCoordinate(segStart.t), my = candles.priceToCoordinate(segStart.p);
  if (mx !== null && my !== null) {
    ctx.fillStyle = '#ffffff';
    ctx.beginPath(); ctx.arc(mx, my, 4, 0, Math.PI * 2); ctx.fill();
  }
}

}
function drawSegLine(ctx, ts, s, color, dashed) {
  const x1 = ts.timeToCoordinate(s.t1), x2 = ts.timeToCoordinate(s.t2);
  const y1 = candles.priceToCoordinate(s.p1), y2 = candles.priceToCoordinate(s.p2);
  if (x1 === null || x2 === null || y1 === null || y2 === null) return;
  ctx.strokeStyle = color;
  ctx.setLineDash(dashed ? [5, 5] : []);
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  ctx.setLineDash([]);
}
function openProps(obj) {
  selObj = obj;
  const isH = obj.type === 'h';
  el('inP1').value = isH ? getHL()[obj.i] : getSegs()[obj.i].p1;
  el('inP2').value = isH ? '' : getSegs()[obj.i].p2;
  el('inT1').value = isH ? '' : fmtTime(getSegs()[obj.i].t1);
  el('inT2').value = isH ? '' : fmtTime(getSegs()[obj.i].t2);
  el('spP2').style.display = isH ? 'none' : '';
  el('spT1').style.display = isH ? 'none' : '';
  el('spT2').style.display = isH ? 'none' : '';
  el('props').style.display = 'flex';
}
function closeProps() { selObj = null; el('props').style.display = 'none'; redrawHL(); redrawOv(); }
function applyProps() {
  if (!selObj) return;
  if (selObj.type === 'h') {
    const arr = getHL();
    const p = parseFloat(el('inP1').value);
    if (isFinite(p)) { arr[selObj.i] = p; saveArr(hlKey(), arr); }
  } else {
    const arr = getSegs(), s = arr[selObj.i];
    const p1 = parseFloat(el('inP1').value), p2 = parseFloat(el('inP2').value);
    const t1 = parseTime(el('inT1').value), t2 = parseTime(el('inT2').value);
    if (isFinite(p1)) s.p1 = p1;
    if (isFinite(p2)) s.p2 = p2;
    if (t1 !== null) s.t1 = t1;
    if (t2 !== null) s.t2 = t2;
    saveArr(segKey(), arr);
  }
  closeProps();
}
function delSel() {
  if (!selObj) return;
  const k = selObj.type === 'h' ? hlKey() : segKey();
  const arr = getArr(k); arr.splice(selObj.i, 1); saveArr(k, arr);
  closeProps();
}

function ema(vals, n) {
  const k = 2 / (n + 1); let prev = null;
  return vals.map(v => { prev = prev === null ? v : v * k + prev * (1 - k); return prev; });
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
    out.push({ time: chart._T(data[i]), value: l === 0 ? 100 : 100 - 100 / (1 + g / l) });
  }
  return out;
}

function makeChart(intraday) {
  if (chart) chart.remove();
  const box = el('live');
  chart = LightweightCharts.createChart(box, {
    width: window.innerWidth - 32, height: Math.max(460, window.innerHeight - 170),
    layout: { background: { color: '#131722' }, textColor: '#d1d4dc', fontSize: 12 },
    grid: { vertLines: { color: '#1f2733' }, horzLines: { color: '#1f2733' } },
    timeScale: { borderColor: '#2a2e39', timeVisible: intraday, secondsVisible: false, rightOffset: 5, barSpacing: 8 },
    rightPriceScale: { borderColor: '#2a2e39', scaleMargins: { top: 0.1, bottom: 0.25 } },
    crosshair: { mode: 0, vertLine: { width: 1, color: '#758696', style: 3, labelBackgroundColor: '#2a2e39' }, horzLine: { width: 1, color: '#758696', style: 3, labelBackgroundColor: '#2a2e39' } },
  });
  const T = d => intraday ? d.t : d.d;
  chart._T = T;
  const cv = el('ov');
  cv.width = window.innerWidth - 32; cv.height = Math.max(460, window.innerHeight - 170);
  candles = chart.addCandlestickSeries({
    upColor: '#26a69a', downColor: '#ef5350', borderVisible: false,
    wickUpColor: '#26a69a', wickDownColor: '#ef5350',
  });
  svM = chart.addHistogramSeries({ priceScaleId: 'macd' });
  svMACD = chart.addLineSeries({ priceScaleId: 'macd', color: '#4aa3ff', lineWidth: 1 });
  svSIG = chart.addLineSeries({ priceScaleId: 'macd', color: '#e0a800', lineWidth: 1 });
  svRSI = chart.addLineSeries({ priceScaleId: 'rsi', color: '#b48ce0', lineWidth: 1 });
  svVOL = chart.addHistogramSeries({ priceScaleId: 'vol', priceFormat: { type: 'volume' } });
  svOI = chart.addLineSeries({ priceScaleId: 'oi', color: '#e0a800', lineWidth: 1 });
  svSMA = chart.addLineSeries({ color: '#5b9bd5', lineWidth: 2 });
  svSMA50 = chart.addLineSeries({ color: '#ff9f43', lineWidth: 1 });
  svEMA = chart.addLineSeries({ color: '#e91e63', lineWidth: 1 });
  svBBM = chart.addLineSeries({ color: '#4a5568', lineWidth: 1, lineStyle: 2 });
  svBBU = chart.addLineSeries({ color: '#4a5568', lineWidth: 1 });
  svBBL = chart.addLineSeries({ color: '#4a5568', lineWidth: 1 });
  svADX = chart.addLineSeries({ priceScaleId: 'rsi', color: '#00d2d3', lineWidth: 1 });
  applyCuts();

  let dx = 0, dy = 0, dragged = false, dragCut = null;
  box.onmousedown = e => {
    dx = e.clientX; dy = e.clientY; dragged = false;
    const rect = box.getBoundingClientRect();
    const H = cv.height;
    const y = e.clientY - rect.top;
    if (el('ckPANE').checked) {
      for (let k = 0; k < 4; k++) {
        if (Math.abs(y - H * cuts[k]) < 6) {
          dragCut = k;
          chart.applyOptions({ handleScroll: false, handleScale: false });
          break;
        }
      }
    }
  };
  box.onmousemove = e => {
    const rect = box.getBoundingClientRect();
    const H = cv.height;
    const y = e.clientY - rect.top;
    if (dragCut !== null) {
      const lo = dragCut === 0 ? 0.2 : cuts[dragCut - 1] + 0.03;
      const hi = dragCut === 3 ? 0.97 : cuts[dragCut + 1] - 0.03;
      cuts[dragCut] = Math.max(lo, Math.min(hi, y / H));
      applyCuts(); redrawOv(); dragged = true;
      return;
    }
    if (el('ckPANE').checked) {
      let near = false;
      for (let k = 0; k < 4; k++) if (Math.abs(y - H * cuts[k]) < 6) { near = true; break; }
      box.style.cursor = near ? 'ns-resize' : '';
    }
  };
  box.onmouseup = e => {
    if (dragCut !== null) {
      saveCuts();
      chart.applyOptions({ handleScroll: true, handleScale: true });
    }
    dragCut = null;
    dragged = Math.hypot(e.clientX - dx, e.clientY - dy) > 5;
  };

  chart.subscribeClick(param => {
    if (!param.point || dragged) return;
    const price = candles.coordinateToPrice(param.point.y);
    if (drawMode === 'h') {
      if (price === null || isNaN(price)) return;
      const arr = getHL(); arr.push(Math.round(price * 10000) / 10000);
      saveArr(hlKey(), arr); redrawHL(); return;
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
    if (best) openProps(best); else closeProps();
  });
  chart.subscribeCrosshairMove(param => {
    if (drawMode === 's' && segStart && param.point) {
      const t = param.time !== undefined ? param.time : chart.timeScale().coordinateToTime(param.point.x);
      const p = candles.coordinateToPrice(param.point.y);
      if (t !== null && p !== null && !isNaN(p))
        preview = { t1: segStart.t, p1: segStart.p, t2: t, p2: p };
    } else preview = null;
    redrawOv();
  });
  chart.timeScale().subscribeVisibleLogicalRangeChange(() => redrawOv());
  window.addEventListener('resize', () => {
    chart.applyOptions({ width: window.innerWidth - 32 });
    cv.width = window.innerWidth - 32; redrawOv();
  });
}

function adxVals(data, n) {
  if (data.length < 2 * n + 2) return [];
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
  const dxs = [], idxs = [];
  for (let i = n; i < tr.length; i++) {
    sP = sP - sP / n + pdm[i];
    sN = sN - sN / n + ndm[i];
    sT = sT - sT / n + tr[i];
    const diP = 100 * sP / sT, diN = 100 * sN / sT;
    dxs.push(100 * Math.abs(diP - diN) / ((diP + diN) || 1));
    idxs.push(i + 1);
  }
  if (dxs.length < n) return [];
  let a = 0;
  for (let k = 0; k < n; k++) a += dxs[k];
  a /= n;
  const res = [{ i: idxs[n - 1], v: a }];
  for (let k = n; k < dxs.length; k++) {
    a = (a * (n - 1) + dxs[k]) / n;
    res.push({ i: idxs[k], v: a });
  }
  return res;
}

let rsiLines = [];

function updateSeries(data) {
  const T = chart._T;
  candles.setData(data.map(d => ({ time: T(d), open: d.o, high: d.h, low: d.l, close: d.c })));
  svVOL.setData(data.map(d => ({ time: T(d), value: d.v,
    color: d.c >= d.o ? 'rgba(38,166,154,0.4)' : 'rgba(239,83,80,0.4)' })));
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
  svADX.setData(adxVals(data, 14).map(r => ({ time: T(data[r.i]), value: r.v })));
  const hasOI = data.some(d => d.oi > 0);
  svOI.applyOptions({ visible: hasOI });
  svOI.setData(data.map(d => ({ time: T(d), value: d.oi })));
  const rs = rsiVals(data, 14);
  svRSI.setData(rs);
  svRSI.applyOptions({ visible: rs.length > 0 });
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
    svMACD.setData(macd.slice(25).map((x, i) => ({ time: x.t, value: x.v })));
    svSIG.setData(macd.slice(25).map((x, i) => ({ time: x.t, value: sig[i] })));
    svM.setData(macd.slice(25).map((x, i) => ({ time: x.t, value: x.v - sig[i],
      color: x.v - sig[i] >= 0 ? 'rgba(38,166,154,0.5)' : 'rgba(239,83,80,0.5)' })));
    svMACD.applyOptions({ visible: true }); svSIG.applyOptions({ visible: true });
    svM.applyOptions({ visible: true });
  } else {
    svMACD.applyOptions({ visible: false }); svSIG.applyOptions({ visible: false });
    svM.applyOptions({ visible: false });
  }
  redrawHL(); redrawOv(); applyChecks();
}

function applyChecks() {
  if (!svSMA) return;
  svSMA.applyOptions({ visible: el('ckSMA').checked });
  svVOL.applyOptions({ visible: el('ckVOL').checked });
  svOI.applyOptions({ visible: el('ckOI').checked && svOI.options().visible });
  svRSI.applyOptions({ visible: el('ckRSI').checked && svRSI.options().visible });
  const macdOk = svMACD.options().visible;
  svMACD.applyOptions({ visible: el('ckMACD').checked && macdOk });
  svSIG.applyOptions({ visible: el('ckMACD').checked && macdOk });
  svM.applyOptions({ visible: el('ckMACD').checked && macdOk });
  svSMA50.applyOptions({ visible: el('ckSMA50').checked });
  svEMA.applyOptions({ visible: el('ckEMA').checked });
  svBBM.applyOptions({ visible: el('ckBB').checked });
  svBBU.applyOptions({ visible: el('ckBB').checked });
  svBBL.applyOptions({ visible: el('ckBB').checked });
  svADX.applyOptions({ visible: el('ckADX').checked });
}

async function load(manual) {
  const inst = el('instSel').value;
  const tf = el('tfSel').value;
  const resp = await fetch('/api/quotes?inst=' + inst + '&tf=' + tf);
  const data = await resp.json();
  const intraday = tf !== 'D';
  const key = inst + '|' + tf;
  segStart = null; preview = null;
  if (chart && key === lastKey) {
    updateSeries(data);
  } else {
    makeChart(intraday);
    updateSeries(data);
    chart.timeScale().fitContent();
    lastKey = key;
  }
}

el('instSel').addEventListener('change', () => { localStorage.setItem('inst', el('instSel').value); fillTf(); lastKey = ""; load(); });
el('tfSel').addEventListener('change', () => { localStorage.setItem('tf', el('tfSel').value); lastKey = ""; load(); });
['ckSMA', 'ckSMA50', 'ckEMA', 'ckBB', 'ckVOL', 'ckOI', 'ckRSI', 'ckMACD', 'ckADX', 'ckPANE'].forEach(id => {
  el(id).checked = sel(id, ['ckSMA', 'ckVOL', 'ckPANE'].includes(id) ? '1' : '0') === '1';
  el(id).addEventListener('change', () => { localStorage.setItem(id, el(id).checked ? '1' : '0'); applyChecks(); redrawOv(); });
});
el('indBtn').addEventListener('click', e => { e.stopPropagation(); el('wlPanel').classList.remove('open'); el('indPanel').classList.toggle('open'); });
document.addEventListener('click', e => { if (!el('indPanel').contains(e.target)) el('indPanel').classList.remove('open'); });
function pickInst(k, tf) {
  const instChanged = el('instSel').value !== k;
  if (instChanged) { el('instSel').value = k; localStorage.setItem('inst', k); fillTf(); }
  if (tf !== undefined) { el('tfSel').value = tf; localStorage.setItem('tf', tf); }
  if (instChanged) el('instSel').dispatchEvent(new Event('change'));
  else el('tfSel').dispatchEvent(new Event('change'));
  buildWatchlist();
  el('wlPanel').classList.remove('open');
}
function buildWatchlist() {
  const list = el('wlPanel');
  const cur = el('instSel').value;
  list.innerHTML = Object.keys(INSTRUMENTS).map(k =>
    '<div class="wl-item' + (k === cur ? ' active' : '') + '">' +
    '<div class="wl-row">' +
    '<span class="wl-name" data-inst="' + k + '">' + INSTRUMENTS[k].label + '</span>' +
    '<span class="wl-tfs">' + INSTRUMENTS[k].timeframes.map(tf =>
      '<span class="wl-tf" data-inst="' + k + '" data-tf="' + tf[0] + '">' + tf[0] + '</span>').join('') +
    '</span></div></div>').join('');
  list.querySelectorAll('.wl-item').forEach(item => {
    const k = item.querySelector('.wl-name').dataset.inst;
    item.onclick = () => { if (el('instSel').value !== k) pickInst(k); };
    item.querySelectorAll('.wl-tf').forEach(btn => {
      btn.onclick = e => { e.stopPropagation(); pickInst(k, btn.dataset.tf); };
    });
  });
}
el('instSel').addEventListener('change', buildWatchlist);
el('wlBtn').addEventListener('click', e => { e.stopPropagation(); el('indPanel').classList.remove('open'); el('wlPanel').classList.toggle('open'); });
document.addEventListener('click', e => { if (!el('wlPanel').contains(e.target)) el('wlPanel').classList.remove('open'); });
setInterval(redrawOv, 400);

fillInst();
fillTf();
buildWatchlist();
load();
</script>
<div class="foot">
  <span>обратная связь:</span>
  <input id="fbMsg" placeholder="ваше сообщение или предложение">
  <input id="fbTrap" style="display:none" tabindex="-1">
  <button class="btn" onclick="sendFb()">Отправить</button>
  <span id="fbOk"></span>
  <div class="legal">МиниТ · данные формы используются только для ответа вам</div>
</div>
<script>
async function sendFb() {
  const q = s => document.getElementById(s);
  const r = await fetch('/feedback', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({msg: q('fbMsg').value, email: '', trap: q('fbTrap').value})});
  const j = await r.json();
  q('fbOk').textContent = j.ok ? 'спасибо, принято!' : (j.err || 'не получилось');
  if (j.ok) { q('fbMsg').value = ''; q('fbMail').value = ''; }
}
</script>
</body>
</html>
"""

FEEDBACK_FILE = os.path.expanduser("~/trading/feedback.log")

@app.route("/feedback", methods=["POST"])
def feedback():
    data = request.get_json(silent=True) or {}
    if data.get("trap"):
        return jsonify({"ok": True})
    msg = (data.get("msg") or "").strip()[:2000]
    email = (data.get("email") or "").strip()[:100]
    if not msg:
        return jsonify({"ok": False, "err": "напишите сообщение"})
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "?")
    ts = __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(FEEDBACK_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": ts, "ip": ip, "email": email, "msg": msg},
                           ensure_ascii=False) + "\n")
    return jsonify({"ok": True})

@app.route("/")
def index():
    return PAGE.replace("{inst_json}", json.dumps(INSTRUMENTS, ensure_ascii=False))

@app.route("/rebuild")
def rebuild():
    subprocess.run(["python3", "build.py"], cwd=TRADING, capture_output=True, timeout=300)
    return redirect("/")

@app.route("/charts/<name>")
def chart_png(name):
    return send_from_directory(CHARTS, name)

@app.route("/static/<name>")
def static_file(name):
    return send_from_directory(os.path.join(TRADING, "static"), name)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
