#!/bin/bash
python3 - <<'PYLOAD'
import json, ssl, urllib.request
import pandas as pd

BASE = "/home/padomir/trading/base"
ctx = ssl._create_unverified_context()

def iss(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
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

# --- RGBIF: дневки фьючерса, последний месяц наращивается поверх базы ---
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
old = pd.read_csv(p) if pd.io.common.file_exists(p) else new.iloc[0:0]
mrg = pd.concat([old, new], ignore_index=True).drop_duplicates(subset="date", keep="last")
mrg["_k"] = pd.to_datetime(mrg["date"], format="%d.%m.%Y")
mrg.sort_values("_k").drop(columns="_k").to_csv(p, index=False)
print("RGBIF обновлён:", len(new), "строк, до", new["date"].iloc[-1])

# --- ОФЗ 26238: часики, полная перезаливка за 6 месяцев ---
u = ("https://iss.moex.com/iss/engines/stock/markets/bonds/"
     "securities/SU26238RMFS4/candles.json"
     f"?interval=60&from={(pd.Timestamp.today() - pd.DateOffset(months=6)).date()}"
     "&iss.meta=off&iss.only=candles")
c = fetch(u, "candles")
hourly = pd.DataFrame({
    "dt": pd.to_datetime(c["begin"]),
    "open": c["open"], "high": c["high"], "low": c["low"],
    "close": c["close"], "vol": c["volume"].astype(float)})
hourly.to_csv(f"{BASE}/ofz26238_1h.csv", index=False)
print("ОФЗ 1ч:", len(hourly), "баров, до", hourly["dt"].max())

# --- ОФЗ 26238: минутки за последние 5 дней (у ISS глубина мала) ---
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
old = pd.read_csv(p2, parse_dates=["dt"]) if pd.io.common.file_exists(p2) else mins.iloc[0:0]
pd.concat([old, mins], ignore_index=True).drop_duplicates(subset="dt").sort_values("dt").to_csv(p2, index=False)
print("минутки:", len(mins), "новых баров, до", mins["dt"].max())

# --- обрезка истории: дневки и часики 6 месяцев, минутки 10 дней ---
def trim_history():
    cut = pd.Timestamp.today() - pd.DateOffset(months=6)
    d = pd.read_csv(f"{BASE}/rgbif_daily.csv")
    dt = pd.to_datetime(d["date"], format="%d.%m.%Y")
    n0 = len(d); d = d[dt >= cut.normalize()]
    d.to_csv(f"{BASE}/rgbif_daily.csv", index=False)
    print(f"дневки: осталось {len(d)} из {n0} (с {d['date'].min()})")
    h = pd.read_csv(f"{BASE}/ofz26238_1h.csv", parse_dates=["dt"])
    n0 = len(h); h = h[h["dt"] >= cut]
    h.to_csv(f"{BASE}/ofz26238_1h.csv", index=False)
    print(f"часики: осталось {len(h)} из {n0}")
    m = pd.read_csv(f"{BASE}/ofz26238_1min.csv", parse_dates=["dt"])
    cutm = pd.Timestamp.today() - pd.DateOffset(days=10)
    n0 = len(m); m = m[m["dt"] >= cutm]
    m.to_csv(f"{BASE}/ofz26238_1min.csv", index=False)
    print(f"минутки: осталось {len(m)} из {n0}")
trim_history()
PYLOAD
python3 /home/padomir/trading/build.py
