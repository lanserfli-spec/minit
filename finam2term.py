#!/usr/bin/env python3
"""Финам -> терминал (date,open,high,low,close,vol,oi).
Понимает дневки и тики, ',' и ';', CRLF, объёмы вида 47,032,130.
Запуск: python3 finam2term.py выгрузка_финам.csv base/имя.csv"""
import sys
from collections import OrderedDict
from datetime import datetime

src, dst = sys.argv[1], sys.argv[2]
bars, cols, n, sep = OrderedDict(), {}, 0, ","

for line in open(src, encoding="utf-8", errors="replace"):
    line = line.rstrip("\r\n")
    if not line.strip():
        continue
    if not cols:
        sep = ";" if line.count(";") > line.count(",") else ","
        p = [x.strip() for x in line.split(sep)]
        if p and p[0].startswith("<"):
            cols = {c.strip("<>").upper(): i for i, c in enumerate(p)}
            continue
        cols = {"DATE": 2, "TIME": 3, "LAST": 4, "VOL": 5}  # файл без шапки
        p = [x.strip() for x in line.split(sep)]
    else:
        p = [x.strip() for x in line.split(sep)]
    if len(p) <= max(cols.values()):
        continue
    raw_date = p[cols["DATE"]]
    date = None
    for fmt in ("%Y%m%d", "%d.%m.%Y", "%d/%m/%Y"):
        try:
            date = datetime.strptime(raw_date, fmt)
            break
        except ValueError:
            pass
    if date is None:
        continue
    if "VOL" in cols:
        raw = p[cols["VOL"]].replace(",", "").replace(" ", "").replace("\xa0", "")
        vol = float(raw) if raw else 0.0
    else:
        vol = 0.0
    pc = "CLOSE" if "CLOSE" in cols else ("LAST" if "LAST" in cols else None)
    if not pc:
        continue
    price = float(p[cols[pc]])
    if all(k in cols for k in ("OPEN", "HIGH", "LOW")):
        o, h, l = (float(p[cols[k]]) for k in ("OPEN", "HIGH", "LOW"))
    else:
        o = h = l = price
    t = None
    if "TIME" in cols and p[cols["TIME"]].isdigit() and p[cols["TIME"]] != "000000":
        t = datetime.strptime(p[cols["TIME"]][:6].zfill(6), "%H%M%S").replace(second=0, microsecond=0)
    key = (date, t)
    b = bars.get(key)
    if b is None:
        bars[key] = [o, h, l, price, vol]
    else:
        b[1] = max(b[1], h); b[2] = min(b[2], l); b[3] = price; b[4] += vol

with open(dst, "w", encoding="utf-8") as out:
    for (d, t), (o, h, l, c, v) in bars.items():
        ds = d.strftime("%d.%m.%Y")
        if t is None:
            out.write(f"{ds},{o},{h},{l},{c},{v},0\n")
        else:
            out.write(f"{ds} {t.strftime('%H:%M')},{o},{h},{l},{c},{v},0\n")
        n += 1
print(f"записано баров: {n} -> {dst}")
