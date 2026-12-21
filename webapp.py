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
  <link rel="stylesheet" href="/static/style.css">
<script src="/static/chart.js"></script>
<script src="/static/draw.js"></script>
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
try {
  const c = JSON.parse(localStorage.getItem('cuts') || 'null');
  if (Array.isArray(c) && c.length === 4) cuts = c;
} catch (e) {}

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

let rsiLines = [];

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
  svDIP.applyOptions({ visible: el('ckADX').checked });
  svDIN.applyOptions({ visible: el('ckADX').checked });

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
