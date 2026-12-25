#!/bin/bash
# Подкачка истории котировок (данные в ~/.minit)
# Режимы: bash chart_update.sh        — подкачка + обрезка + перерисовка
#         bash chart_update.sh trim   — только обрезка по настройкам + перерисовка
MODE="${1:-all}"
if [ ! -f "$HOME/.minit/update_on" ]; then
  echo "Подкачка выключена кнопкой — пропуск"
  exit 0
fi
python3 - "$MODE" <<'PYLOAD'
import json, ssl, urllib.request, os, sys, warnings, subprocess
import pandas as pd
warnings.filterwarnings('ignore')

BASE = os.path.expanduser("~/.minit/base")
CONF = os.path.expanduser("~/.minit/base_settings.conf")
MODE = sys.argv[1] if len(sys.argv) > 1 else "all"
os.makedirs(BASE, exist_ok=True)

def read_settings():
    cfg = {'daily_months': 6, 'hourly_months': 2, 'minute_days': 10,
           'daily_max_bars': 0, 'hourly_max_bars': 0, 'minute_max_bars': 0}
    if os.path.exists(CONF):
        for line in open(CONF):
            line = line.split('#')[0].strip()
            if '=' in line:
                k, v = line.split('=', 1)
                k = k.strip()
                if k in cfg:
                    try:
                        cfg[k] = float(v.strip())
                    except ValueError:
                        pass
    return cfg

cfg = read_settings()
print("Настройки:", cfg)

def iss(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30, context=ssl._create_unverified_context()) as r:
        return json.load(r)

def fetch(url, block):
    rows, start = [], 0
    while True:
        d = iss(f"{url}{'&' if '?' in url else '?'}start={start}")
        blk = d.get(block)
        if blk is None or not blk["data"]:
            break
        rows += [dict(zip(blk["columns"], r)) for r in blk["data"]]
        start += len(blk["data"])
    return pd.DataFrame(rows)

if MODE != "trim":
    # --- RGBIF: дневки, наращивание поверх базы ---
    months = pd.period_range(end=pd.Timestamp.today(), periods=7, freq="M")
    parts = []
    for m in months:
        u = (f"https://iss.moex.com/iss/history/engines/futures/markets/forts/"
             f"securities/RGBIF.json?from={m.start_time.date()}&till={m.end_time.date()}"
             f"&iss.meta=off&iss.only=history")
        d = fetch(u, "history")
        if len(d):
            parts.append(d)
    h = pd.concat(parts, ignore_index=True).drop_duplicates(subset="TRADEDATE", keep="last")
    h["oi"] = h["OPENPOSITION"] if "OPENPOSITION" in h.columns else float("nan")
    new = pd.DataFrame({
        "date": pd.to_datetime(h["TRADEDATE"]).dt.strftime("%d.%m.%Y"),
        "open": h["OPEN"], "high": h["HIGH"], "low": h["LOW"], "close": h["CLOSE"],
        "vol": h["VOLUME"].astype(float), "oi": h["oi"].astype(float)})
    p = f"{BASE}/rgbif_daily.csv"
    old = pd.read_csv(p) if os.path.exists(p) else new.iloc[0:0]
    mrg = pd.concat([old, new], ignore_index=True).drop_duplicates(subset="date", keep="last")
    mrg["_k"] = pd.to_datetime(mrg["date"], format="%d.%m.%Y")
    mrg.sort_values("_k").drop(columns="_k").to_csv(p, index=False)
    print("RGBIF обновлён:", len(new), "строк, до", new["date"].iloc[-1])

    # --- ОФЗ 26238: часики, полная перезаливка на глубину из настроек ---
    hm = int(cfg["hourly_months"]) or 2
    u = ("https://iss.moex.com/iss/engines/stock/markets/bonds/"
         "securities/SU26238RMFS4/candles.json"
         f"?interval=60&from={(pd.Timestamp.today() - pd.DateOffset(months=hm)).date()}"
         "&iss.meta=off&iss.only=candles")
    c = fetch(u, "candles")
    hourly = pd.DataFrame({
        "dt": pd.to_datetime(c["begin"]),
        "open": c["open"], "high": c["high"], "low": c["low"],
        "close": c["close"], "vol": c["volume"].astype(float)})
    hourly.to_csv(f"{BASE}/ofz26238_1h.csv", index=False)
    print("ОФЗ 1ч:", len(hourly), "баров, до", hourly["dt"].max())

    # --- ОФЗ 26238: минутки за последние 5 дней ---
    u = ("https://iss.moex.com/iss/engines/stock/markets/bonds/"
         "securities/SU26238RMFS4/candles.json"
         f"?interval=1&from={(pd.Timestamp.today() - pd.DateOffset(days=5)).date()}"
         "&iss.meta=off&iss.only=candles")
    c1 = fetch(u, "candles")
    mins = pd.DataFrame({
        "dt": pd.to_datetime(c1["begin"]),
        "open": c1["open"], "high": c1["high"], "low": c1["low"],
        "close": c1["close"], "vol": c1["volume"].astype(float)})
    p2 = f"{BASE}/ofz26238_1min.csv"
    old = pd.read_csv(p2, parse_dates=["dt"]) if os.path.exists(p2) else mins.iloc[0:0]
    pd.concat([old, mins], ignore_index=True).drop_duplicates(subset="dt").sort_values("dt").to_csv(p2, index=False)
    print("минутки:", len(mins), "новых баров, до", mins["dt"].max())

# --- обрезка по настройкам ---
def trim(name, path, bars_key, months_key=None, days_key=None, datecol=None, fmt=None):
    if not os.path.exists(path):
        print(name, ": файла пока нет")
        return
    df = pd.read_csv(path)
    t = None
    if datecol:
        if fmt:
            t = pd.to_datetime(df[datecol], format=fmt, errors="coerce")
        else:
            t = pd.to_datetime(df[datecol], errors="coerce")
    n0 = len(df)
    if t is not None:
        cut = None
        if months_key and cfg[months_key] > 0:
            cut = pd.Timestamp.today() - pd.DateOffset(months=cfg[months_key])
        if days_key and cfg[days_key] > 0:
            cut = pd.Timestamp.today() - pd.DateOffset(days=cfg[days_key])
        if cut is not None:
            keep = t >= cut
            df, t = df[keep], t[keep]
    nb = int(cfg[bars_key])
    if nb > 0 and nb < len(df):
        df, t = df.tail(nb), (t.tail(nb) if t is not None else None)
    if t is not None:
        df = df.assign(_k=t).dropna(subset=["_k"]).sort_values("_k").drop(columns="_k")
    df.to_csv(path, index=False)
    print(f"{name}: осталось {len(df)} из {n0}")

trim("дневки",  f"{BASE}/rgbif_daily.csv",   "daily_max_bars",  months_key="daily_months",
     datecol="date", fmt="%d.%m.%Y")
trim("часики",  f"{BASE}/ofz26238_1h.csv",   "hourly_max_bars", months_key="hourly_months",
     datecol="dt")
trim("минутки", f"{BASE}/ofz26238_1min.csv", "minute_max_bars", days_key="minute_days",
     datecol="dt")

# перерисовка PNG не нужна: у терминала свои графики в браузере
PYLOAD
