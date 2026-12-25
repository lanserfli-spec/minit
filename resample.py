import calendar, csv, glob, json, os, subprocess
from collections import OrderedDict
from datetime import datetime
from parsers import *

def resample_daily(rows, mode):
    out = OrderedDict()
    for r in rows:
        d = datetime.fromtimestamp(r["t"])
        if mode == "MN":
            bucket = int(datetime(d.year, d.month, 1).timestamp())
        elif mode == "W":
            mon = d - timedelta(days=d.weekday())
            bucket = int(datetime(mon.year, mon.month, mon.day).timestamp())
        elif mode == "2D":
            bucket = int(datetime(d.year, d.month, d.day).timestamp())
            bucket -= bucket % 172800
        else:
            bucket = int(datetime(d.year, d.month, d.day).timestamp())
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



