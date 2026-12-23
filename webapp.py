# ============================================================================
# МиниТ — Мини-Терминал_v01 (Flask + Lightweight Charts v4.2.3)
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
BASE = os.path.expanduser("~/trading/base")
CHARTS = os.path.expanduser("~/trading/charts")
app = Flask(__name__)

INSTRUMENTS = {
    "rgbif": {"label": "RGBIF — фьючерс", "folder": "rgbif_daily", "kind": "moex_csv",
              "timeframes": [["D", "день"]]},
     "ofz26238": {"label": "ОФЗ 26238 — фьючерс", "folder": "ofz26238_1min.csv", "kind": "csv_dt",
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

def parse_csv_dt(path):
    rows = []
    for line in read_text(path).splitlines()[1:]:
        p = line.strip().split(",")
        if len(p) < 6:
            continue
        try:
            t = datetime.strptime(p[0], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        rows.append({"t": calendar.timegm(t.timetuple()), "d": "",
                     "o": to_float(p[1]), "h": to_float(p[2]),
                     "l": to_float(p[3]), "c": to_float(p[4]),
                     "v": to_int(p[5]), "oi": 0})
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
    if cfg["kind"] == "csv_dt":
        path = os.path.join(BASE, cfg["folder"])
        if not os.path.exists(path):
            return jsonify([])
        rows = parse_csv_dt(path)
    else:
        path = newest(cfg["folder"], "*.csv" if cfg["kind"] == "moex_csv" else "*.txt")
        if not path:
            return jsonify([])
        rows = parse_moex_csv(path) if cfg["kind"] == "moex_csv" else parse_finam_txt(path)
    if tf != "D" and tf != "1":
        rows = resample(rows, int(tf))
    from_t = request.args.get("from", type=int)
    if from_t:
        rows = [r for r in rows if r["t"] >= from_t]
    return jsonify(rows)

PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Мини-терминал</title>
<script src="/static/lightweight-charts.js"></script>
  <link rel="stylesheet" href="/static/style.css">
  <link rel="icon" type="image/x-icon" href="/static/favicon.ico">
<script src="/static/chart.js" defer></script>
<script src="/static/draw.js" defer></script>
<script src="/static/ind.js" defer></script>
<script src="/static/ui.js" defer></script>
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
      <label><input type="checkbox" id="ckSMA50"> <span id="lblSMA50">SMA50</span></label>
      <label><input type="checkbox" id="ckEMA"> EMA 20</label>
      <label><input type="checkbox" id="ckBB"> Bollinger (20,2)</label>
      <label><input type="checkbox" id="ckVOL" checked> Объём</label>
      <label><input type="checkbox" id="ckOI"> OI</label>
      <label><input type="checkbox" id="ckRSI"> RSI</label>
      <label><input type="checkbox" id="ckMACD"> MACD</label>
      <label><input type="checkbox" id="ckADX"> ADX</label>
    </div>
  </div>
  <button class="btn" onclick="load(true)">Обновить</button>
  <button class="btn" id="btnH" onclick="setMode('h')">Горизонталь</button>
  <button class="btn" id="btnS" onclick="setMode('s')">Отрезок</button>
  <button class="btn" id="btnV" onclick="setMode('v')">Вертикаль</button>
  <button class="btn" onclick="clearAll()">Стереть</button>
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
<div class="note">мышь — движение и зум; «Горизонталь» — щелчок ставит уровень; «Отрезок» — два щелчка</div>
<div id="live">
  <div id="panMain" class="pan main"><canvas id="ov"></canvas></div>
  <div id="chipBar"><div id="chips"></div><button class="btn btn-mini" id="btnBar" onclick="toggleChips()" title="Свернуть/развернуть полосу">▾</button></div>
  <div id="panRSI" class="pan"><canvas id="ovR"></canvas></div>
  <div id="panMACD" class="pan"><canvas id="ovM"></canvas></div>
  <div id="panADX" class="pan"><canvas id="ovA"></canvas></div>

</div>
<script>
const INSTRUMENTS = {inst_json};
</script>
<div class="foot">
  <span>обратная связь:</span>
  <input id="fbMsg" placeholder="ваше сообщение или предложение">
  <input id="fbTrap" style="display:none" tabindex="-1">
  <input id="fbMail" style="display:none" tabindex="-1">
  <button class="btn" onclick="sendFb()">Отправить</button>
  <span id="fbOk"></span>
  <div class="legal">МиниТ · данные формы используются только для ответа вам</div>
</div>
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
