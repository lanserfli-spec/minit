import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
from flask import *
from core import *


def load_rows(cfg):
    """Строки баров инструмента: выбор файла и парсера через фабрику. None — данных нет."""
    if cfg["kind"] == "csv_dt":
        path = os.path.join(BASE, cfg["folder"])
        if not os.path.exists(path):
            return None
        return get_parser("csv_dt").parse(path)
    f = cfg["folder"]
    cands = [f] if os.path.isabs(f) else [os.path.join(BASE, f), os.path.join(ROOT, f)]
    d = next((c for c in cands if os.path.isdir(c) or os.path.isfile(c)), cands[0])
    path = d if os.path.isfile(d) else (newest(d, "*.csv") or newest(d, "*.txt") if d else None)
    if not path:
        print("DEBUG: файл не найден:", f, "| BASE =", BASE, flush=True)
        return None
    with open(path, encoding="utf-8", errors="replace") as fh:
        head = " ".join(fh.readline() for _ in range(10)).lower()
    if "boardid" in head:
        return get_parser("moex_csv").parse(path)
    if "date,open,high,low" in head:
        return get_parser("simple_csv").parse(path)
    return get_parser("finam_txt").parse(path)


@app.route("/favicon.ico")
def favicon():
    # 1x1 прозрачный PNG — чтобы браузер не звал 404
    ico = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
           b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
           b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
           b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82")
    resp = Response(ico, mimetype="image/png")
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@app.route("/api/quotes")
def api_quotes():
    inst = request.args.get("inst", "rgbif")
    tf = request.args.get("tf", "D")
    cfg = INSTRUMENTS.get(inst)
    if not cfg:
        return jsonify([])
    rows = load_rows(cfg)
    if rows is None:
        return jsonify([])
    if tf in ("D", "W", "MN", "2D") and cfg["kind"] == "csv_dt":
        rows = resample_daily(rows, tf)
    elif tf != "D" and tf != "1":
        rows = resample(rows, int(tf))
    from_t = request.args.get("from", type=int)
    if from_t:
        rows = [r for r in rows if r["t"] >= from_t]
    return jsonify(rows)


@app.route("/upstatus")
def upstatus():
    return jsonify({"on": os.path.exists(UPD_FLAG)})


@app.route("/uptoggle", methods=["POST"])
def uptoggle():
    import threading, subprocess
    if os.path.exists(UPD_FLAG):
        os.remove(UPD_FLAG)
        on = False
    else:
        with open(UPD_FLAG, "w") as f:
            f.write("1")
        on = True
        def run_now():
            with open(os.path.join(BASE_DIR, "updater", "update.log"), "ab") as lg:
                subprocess.Popen(["/bin/bash", os.path.join(BASE_DIR, "updater", "chart_update.sh")],
                                 stdout=lg, stderr=subprocess.STDOUT)
        threading.Thread(target=run_now, daemon=True).start()
    return jsonify({"on": on})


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


@app.route("/save_shot", methods=["POST"])
def save_shot():
    import base64, time as _t
    data = request.get_json(silent=True) or {}
    img = data.get("img", "")
    if not img.startswith("data:image/png;base64,"):
        return jsonify({"ok": False})
    os.makedirs(CHARTS, exist_ok=True)
    name = "shot_%s.png" % _t.strftime("%Y%m%d_%H%M%S")
    with open(os.path.join(CHARTS, name), "wb") as f:
        f.write(base64.b64decode(img.split(",", 1)[1]))
    return jsonify({"ok": True, "name": name})
