#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Рисует 3 PNG из ~/chartviewer/base в ~/chartviewer/charts.
Якорь профиля:  python3 make_charts.py 24.12.2026 10:00   (задать якорь)
                python3 make_charts.py off                 (сбросить якорь)
Без аргументов — просто перерисовать графики."""
import os, sys, warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

warnings.filterwarnings('ignore')

HOME = os.path.expanduser('~')
BASE = os.path.join(HOME, 'chartviewer', 'base')
OUT = os.path.join(HOME, 'chartviewer', 'charts')
ANCHOR_FILE = os.path.join(HOME, 'chartviewer', 'anchor.txt')
os.makedirs(OUT, exist_ok=True)
GREEN, RED, PURPLE, ORANGE, BLUE = '#2ca02c', '#d32f2f', '#9467bd', '#ff7f0e', '#3f7fbf'

def pick(cols, *names):
    for n in names:
        if n in cols:
            return cols[n]
    return None

def load(fn):
    df = pd.read_csv(os.path.join(BASE, fn), sep=None, engine='python')
    cols = {c.lower().strip(): c for c in df.columns}
    if 'date' in cols and 'time' in cols:
        ts = pd.to_datetime(df[cols['date']].astype(str) + ' ' + df[cols['time']].astype(str),
                            errors='coerce', dayfirst=True)
    else:
        dtc = pick(cols, 'datetime', 'timestamp', 'date', 'дата') or df.columns[0]
        ts = pd.to_datetime(df[dtc], errors='coerce', dayfirst=True)

    def num(*names):
        c = pick(cols, *names)
        return pd.to_numeric(df[c], errors='coerce') if c else None

    data = dict(o=num('open', 'открытие'),
                h=num('high', 'максимум'),
                l=num('low', 'минимум'),
                c=num('close', 'закрытие', 'last'),
                v=num('volume', 'vol', 'объём', 'объем'),
                oi=num('oi', 'openinterest', 'open_interest'))
    if data['o'] is None or data['c'] is None:
        raise ValueError('нет Open/Close. Колонки: ' + ', '.join(df.columns))
    res = pd.DataFrame({k: (val if val is not None else pd.Series(np.nan, index=df.index))
                        for k, val in data.items()})
    res['ts'] = ts
    return res.dropna(subset=['o', 'c']).reset_index(drop=True)

def sma(s, n):
    return s.rolling(n).mean()

def obv(c, v):
    return (np.sign(c.diff()).fillna(0.0) * v.fillna(0.0)).cumsum()

def mfi(h, l, c, v, n):
    tp = (h + l + c) / 3.0
    mf = tp * v.fillna(0.0)
    pos = mf.where(tp > tp.shift(1), 0.0).rolling(n).sum()
    neg = mf.where(tp < tp.shift(1), 0.0).rolling(n).sum()
    return 100 - 100 / (1 + pos / neg.replace(0, np.nan))

def candles(ax, x, o, h, l, c):
    up = c >= o
    w = 0.8 if len(x) <= 500 else max(0.25, 0.8 * 500.0 / len(x))
    ax.vlines(x, l, h, color=np.where(up, GREEN, RED), lw=0.6, zorder=2)
    ax.bar(x[up], (c - o)[up], w, o[up], color=GREEN, zorder=3)
    ax.bar(x[~up], (c - o)[~up], w, o[~up], color=RED, zorder=3)

def profile(ax, c, v, start=0):
    cc, vv = c.iloc[start:], v.iloc[start:]
    hist, edges = np.histogram(cc, bins=60, weights=vv.fillna(0))
    if hist.max() <= 0:
        return
    centers = (edges[:-1] + edges[1:]) / 2
    xr = ax.get_xlim()[1] - ax.get_xlim()[0]
    for y, w in zip(centers, hist / hist.max() * 0.18 * xr):
        if w > 0:
            ax.barh(y, w, left=ax.get_xlim()[1] - w,
                    height=(edges[1] - edges[0]) * 0.9, color=BLUE, alpha=0.30, zorder=0)
    poc = centers[np.argmax(hist)]
    ax.axhline(poc, color=ORANGE, lw=1.4, zorder=4)
    ax.annotate(f'POC {poc:.3f}', xy=(0.995, poc), xycoords=('axes fraction', 'data'),
                ha='right', va='bottom', color=ORANGE, fontsize=10)

def draw(df, title, outname, daily=False, aidx=None):
    o, h, l, c, v = df['o'], df['h'], df['l'], df['c'], df['v'].fillna(0)
    x = np.arange(len(df))
    n = 5 if (daily and df['oi'].notna().any()) else (4 if daily else 3)
    ratios = [3] + [1] * (n - 1)
    fig, axes = plt.subplots(n, 1, figsize=(16, 3 * n), sharex=True,
                             gridspec_kw={'height_ratios': ratios})
    if n == 1:
        axes = [axes]
    ax = axes[0]
    candles(ax, x, o, h, l, c)
    if daily:
        ax.plot(x, sma(c, 7), color=ORANGE, lw=1.4, label='SMA 7')
        ax.plot(x, sma(c, 14), color=PURPLE, lw=1.4, label='SMA 14')
        ax.legend(loc='upper left', fontsize=9)
    ax.set_xlim(-1, len(df) + 1)
    profile(ax, c, v, aidx or 0)
    ax.axhline(c.iloc[-1], color='gray', ls='--', lw=1)
    ax.annotate(f'{c.iloc[-1]:.3f}', xy=(0.995, c.iloc[-1]), xycoords=('axes fraction', 'data'),
                ha='right', va='bottom', color='gray', fontsize=10)
    ax.set_ylabel('Цена')
    ax.set_title(title, fontsize=14)
    ax2 = axes[1]
    ax2.bar(x, v, 0.7, color=np.where(c >= o, GREEN, RED))
    ax2.set_ylabel('объём')
    ax3 = axes[2]
    ax3.plot(x, obv(c, v), color=PURPLE, lw=1.2)
    ax3.set_ylabel('OBV')
    if daily:
        ax4 = axes[3]
        ax4.plot(x, mfi(h, l, c, v, 7), color=RED, lw=1.4, label='MFI 7')
        ax4.plot(x, mfi(h, l, c, v, 14), color='#4c78a8', lw=1.2, label='MFI 14')
        ax4.axhspan(80, 100, color=RED, alpha=0.08)
        ax4.axhspan(0, 20, color=GREEN, alpha=0.08)
        ax4.set_ylim(-3, 103)
        ax4.set_ylabel('MFI')
        ax4.legend(loc='upper right', fontsize=9)
        if df['oi'].notna().any():
            ax5 = axes[4]
            ax5.plot(x, df['oi'], color='#c96', lw=1.2, marker='.', ms=2)
            ax5.set_ylabel('OI')
    step = max(1, len(df) // 8)
    ticks = x[::step]
    fmt = '%d.%m' if daily else '%d.%m %H:%M'
    labels = [df['ts'].iat[i].strftime(fmt) if pd.notna(df['ts'].iat[i]) else '' for i in ticks]
    for a in axes:
        a.set_xticks(ticks)
        a.set_xticklabels(labels, fontsize=9)
        a.grid(True, ls='-', alpha=0.85, lw=0.7)
        if aidx is not None:
            a.axvline(aidx, color=BLUE, lw=1.6, zorder=6)
    fig.tight_layout()
    path = os.path.join(OUT, outname)
    fig.savefig(path, dpi=100, bbox_inches='tight')
    plt.close(fig)
    print('OK:', path)

JOBS = [
    ('ofz26238_1min.csv', 'ofz26238_1min.png', 'ОФЗ 26238, 1 мин', False),
    ('ofz26238_1h.csv', 'ofz26238_1h.png', 'ОФЗ 26238, 1ч', False),
    ('rgbif_daily.csv', 'rgbif_daily.png', 'RGBIF, дневки', True),
    ('/home/padomir/trading/data/inbox/SRH7-05032026-18122026.csv',
     'srh7_inbox.png', 'SRH7 (inbox), дневки', True),
]

def load_inbox(path):
    """Универсальная загрузка выгрузки из inbox: авто-детект формата и разделителя."""
    import io
    raw = open(path, encoding="utf-8-sig", errors="replace").read().splitlines()
    body = [ln for ln in raw if ln.strip() and not ln.strip().startswith("<")
            and ln.strip().lower() != "history"]
    if not body:
        raise ValueError("в файле нет данных")
    head = body[0]
    sep = ";" if head.count(";") >= head.count(",") else ","
    cols = [c.strip().strip("<>").lower() for c in head.split(sep)]

    def col(*keys):
        # сначала точное совпадение, потом подстрока
        for i, c in enumerate(cols):
            if c in keys:
                return i
        for i, c in enumerate(cols):
            if any(k in c for k in keys):
                return i
        return None

    idx = {
        "ts": col("date", "tradedate"),
        "o": col("open"),
        "h": col("high"),
        "l": col("low", "min"),
        "c": col("close"),
        "v": col("vol"),
        "oi": col("openposition"),
    }
    if idx["ts"] is None or idx["c"] is None:
        raise ValueError(f"не распознан заголовок: {head[:160]} (разделитель {sep!r})")
    recs = []
    for ln in body[1:]:
        parts = [p.strip() for p in ln.split(sep)]
        if len(parts) < max(i for i in idx.values() if i is not None) + 1:
            continue
        recs.append({k: parts[i] for k, i in idx.items() if i is not None})
    df = pd.DataFrame(recs)
    ts = pd.to_datetime(df["ts"], dayfirst=True, errors="coerce")
    out = pd.DataFrame({
        "ts": ts,
        "o": pd.to_numeric(df["o"], errors="coerce") if "o" in df else np.nan,
        "h": pd.to_numeric(df["h"], errors="coerce") if "h" in df else np.nan,
        "l": pd.to_numeric(df["l"], errors="coerce") if "l" in df else np.nan,
        "c": pd.to_numeric(df["c"], errors="coerce"),
        "v": pd.to_numeric(df["v"], errors="coerce") if "v" in df else np.nan,
        "oi": pd.to_numeric(df["oi"], errors="coerce") if "oi" in df else np.nan,
    })
    return out.dropna(subset=["o", "c"]).reset_index(drop=True)

def main():
    if len(sys.argv) > 1:
        arg = ' '.join(sys.argv[1:]).strip()
        if arg.lower() in ('off', 'none', 'нет', 'сброс'):
            if os.path.exists(ANCHOR_FILE):
                os.remove(ANCHOR_FILE)
            print('Якорь сброшен')
        else:
            ts = pd.to_datetime(arg, dayfirst=True, errors='coerce')
            if pd.isna(ts):
                print('Не понял дату якоря:', arg)
            else:
                with open(ANCHOR_FILE, 'w') as f:
                    f.write(str(ts))
                print('Якорь сохранён:', ts)
        return
    anchor_ts = None
    if os.path.exists(ANCHOR_FILE):
        anchor_ts = pd.to_datetime(open(ANCHOR_FILE).read().strip(), errors='coerce')
    for src, dst, ttl, daily in JOBS:
        try:
            df = load_inbox(src) if src.startswith("/") else load(src)
            aidx = None
            if anchor_ts is not None and df['ts'].notna().any():
                pos = int(df['ts'].searchsorted(anchor_ts))
                if 0 < pos < len(df):
                    aidx = pos
            t = ttl + ' — до ' + df['ts'].iloc[-1].strftime('%d.%m.%Y %H:%M' if not daily else '%d.%m.%Y')
            draw(df, t, dst, daily, aidx)
        except Exception as e:
            print('ОШИБКА', src, ':', e)

if __name__ == '__main__':
    main()
