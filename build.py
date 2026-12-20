import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["figure.titlesize"] = 20
import matplotlib.pyplot as plt
plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.grid": True,
    "grid.linestyle": ":",
    "grid.color": "#cccccc",
    "grid.linewidth": 0.8,
})

#!/usr/bin/env python3
# build.py — накопитель данных и генератор графиков ОФЗ 26238 / RGBIF
import glob, os, sys
import pandas as pd

ROOT   = os.path.dirname(os.path.abspath(__file__))
MIN_DIR   = os.path.join(ROOT, "data", "ofz26238_1min")
DAY_DIR   = os.path.join(ROOT, "data", "rgbif_daily")
BASE_DIR  = os.path.join(ROOT, "base")
CHART_DIR = os.path.join(ROOT, "charts")


def parse_anchor(t):
    t = str(t).strip()
    for f in ("%Y-%m-%d %H:%M", "%Y-%m-%d",
              "%d.%m.%Y %H:%M", "%d.%m.%Y",
              "%d.%m.%y %H:%M", "%d.%m.%y"):
        try:
            return pd.to_datetime(t, format=f)
        except (ValueError, TypeError):
            pass
    return pd.to_datetime(t, dayfirst=True)

def parse_mfd_csv(path, has_oi=False):
    rows = []
    with open(path, encoding="utf-8-sig", errors="ignore") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            sep = "," if has_oi else ";"
            p = [x.strip() for x in line.split(sep)]
            try:
                if has_oi:
                    # контракт-резалтс ММВБ: дата, тикеры, open, low, high, close,
                    # ..., trades(10), volume(11), valtoday(12), openposition(13)
                    if not (len(p) >= 14 and len(p[0]) == 10 and p[0].count(".") == 2):
                        continue
                    rows.append({
                        "date": p[0],
                        "open": float(p[3]), "high": float(p[5]),
                        "low": float(p[4]), "close": float(p[6]),
                        "vol": float(p[11]), "oi": float(p[13]),
                        "dt": pd.to_datetime(p[0], dayfirst=True),
                    })
                else:
                    # mfd минутки: тикер;период;дата;время;OHLC;объём
                    if not (len(p) >= 9 and len(p[2]) == 8 and p[2].isdigit()
                            and len(p[3]) == 6 and p[3].isdigit()):
                        continue
                    rows.append({
                        "ticker": p[0], "per": int(p[1]), "date": p[2], "time": p[3],
                        "open": float(p[4]), "high": float(p[5]),
                        "low": float(p[6]), "close": float(p[7]), "vol": float(p[8]),
                        "dt": pd.to_datetime(p[2] + p[3], format="%Y%m%d%H%M%S"),
                    })
            except (ValueError, IndexError):
                continue
    if not rows:
        raise ValueError(f"Не распознал формат: {path}")
    return pd.DataFrame(rows)

def merge_in(df, base_path, key="dt"):
    if os.path.exists(base_path):
        try:
            old = pd.read_csv(base_path)
            old = old.loc[:, ~old.columns.duplicated()].copy()
            df = pd.concat([old, df], ignore_index=True)
        except Exception as e:
            print("старая база не читается, начинаю заново:", e)
    df = df.loc[:, ~df.columns.duplicated()].copy()
    df = df.drop(columns=[c for c in df.columns if str(c).startswith("Unnamed")],
                 errors="ignore")
    # даты пересобираем с нуля из исходных колонок — так в базу
    # не попадают «призраки» от путаницы день/месяц
    if "time" in df.columns:
        df[key] = pd.to_datetime(
            df["date"].astype(str) + df["time"].astype(str),
            format="%Y%m%d%H%M%S", errors="coerce")
    elif "date" in df.columns:
        df[key] = pd.to_datetime(df["date"], format="%d.%m.%Y", errors="coerce")
    else:
        s = df[key]
        if isinstance(s, pd.DataFrame):
            s = s.iloc[:, 0]
        df[key] = pd.to_datetime(s, dayfirst=True, errors="coerce")
    df = (df.dropna(subset=[key])
            .sort_values(key)
            .drop_duplicates(subset=[key], keep="last")
            .reset_index(drop=True))
    df.to_csv(base_path, index=False)
    return df


def build_1min():
    p = os.path.join(BASE_DIR, "ofz26238_1min.csv")
    if not os.path.exists(p):
        print("минутки: нет базы"); return None
    df = pd.read_csv(p)
    df["dt"] = pd.to_datetime(df["dt"], errors="coerce")
    df = df.dropna(subset=["dt"]).sort_values("dt")
    print(f"минутки: {len(df)} баров, до {df['dt'].max()}")
    return df

def build_daily():
    files = glob.glob(os.path.join(DAY_DIR, "*.csv"))
    if not files:
        print("дневки: нет файлов"); return None
    df = pd.concat([parse_mfd_csv(f, has_oi=True) for f in files],
                   ignore_index=True)
    df = merge_in(df, os.path.join(BASE_DIR, "rgbif_daily.csv"))
    print(f"дневки: {len(df)} строк, до "
          + pd.to_datetime(df["date"], format="%d.%m.%Y").max().strftime("%d.%m.%Y"))
    return df

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator


def _obv(close, vol):
    sign = np.sign(close.diff().fillna(0.0))
    return (sign * vol).cumsum()


def _mfi(df, n):
    tp = (df["high"] + df["low"] + df["close"]) / 3
    raw = tp * df["vol"]
    pos = raw.where(tp.diff() > 0, 0.0).rolling(n).sum()
    neg = raw.where(tp.diff() < 0, 0.0).rolling(n).sum()
    return 100 - 100 * pos / (pos + neg)


def _candles(ax, df, width=0.5):
    for i, r in df.iterrows():
        up = r["close"] >= r["open"]
        c = "#2e7d32" if up else "#c62828"
        ax.plot([i, i], [r["low"], r["high"]], color=c, lw=0.5, zorder=1)
        ax.add_patch(plt.Rectangle(
            (i - width / 2, min(r["open"], r["close"])), width,
            max(abs(r["close"] - r["open"]), 1e-5),
            facecolor=c, edgecolor=c, lw=0.3, zorder=2))


def plot_ofz_1min(df):
    df = df.sort_values("dt").reset_index(drop=True)
    df["obv"] = _obv(df["close"], df["vol"])
    step = 0.02

    fig, (ax, axv, axo) = plt.subplots(
        3, 1, figsize=(13, 8), sharex=True,
        gridspec_kw={"height_ratios": [4, 1.2, 1.2], "hspace": 0.06})

    days = df["dt"].dt.date.to_numpy()
    day_starts = [i for i in range(1, len(df)) if days[i] != days[i - 1]]
    for i in day_starts:
        for a in (ax, axv, axo):
            a.axvline(i - 0.5, color="grey", lw=0.6, alpha=0.5)

    _candles(ax, df)

    d0 = next(i for i, d in enumerate(days) if d == days[-1])
    for lv, c in [(df["close"].iloc[d0:].max(), "#2e7d32"),
                  (df["close"].iloc[d0:].min(), "#c62828"),
                  (df["close"].max(), "grey"),
                  (df["close"].min(), "grey")]:
        ax.axhline(lv, color=c, ls="--", lw=0.7, alpha=0.8)
        ax.annotate(f"{lv:.3f}", (len(df) - 1, lv), xytext=(4, 0),
                    textcoords="offset points", va="center",
                    fontsize=8, color=c)

    lo = np.floor(df["close"].min() / step) * step
    prof = df.groupby(((df["close"] - lo) / step).astype(int))["vol"].sum()
    axp = ax.twinx()
    w = -prof.values / prof.values.max() * len(df) * 0.35
    axp.barh(lo + prof.index * step, w, left=len(df),
             height=step * 0.9, color="tab:blue", alpha=0.3)
    axp.set_xticks([])
    axp.set_yticks([])

    ax.set_ylim(df["low"].min() - 0.03, df["high"].max() + 0.03)
    ax.yaxis.set_major_locator(MultipleLocator(step))
    ax.set_title(f"ОФЗ 26238, 1 мин — до {df['dt'].max():%d.%m %H:%M}")
    ax.grid(alpha=0.25)
    ax.xaxis.grid(True, color="#555555", alpha=0.85, lw=1.3)

    colors = ["#2e7d32" if c >= o else "#c62828"
              for c, o in zip(df["close"], df["open"])]
    axv.bar(range(len(df)), df["vol"], width=0.7, color=colors)
    axv.set_ylabel("объём")
    axv.grid(alpha=0.25)
    axv.xaxis.grid(True, color="#777777", alpha=0.65, lw=1.0)

    axo.plot(df["obv"], color="tab:purple", lw=1.0)
    axo.set_ylabel("OBV")
    axo.grid(alpha=0.25)
    axo.xaxis.grid(True, color="#777777", alpha=0.65, lw=1.0)

    mid = [0] + [(a + b) // 2
                 for a, b in zip(day_starts, day_starts[1:] + [len(df)])]
    axo.set_xticks(mid)
    axo.set_xticklabels([str(d) for d in sorted(set(days))])

    out = os.path.join(CHART_DIR, "ofz26238_1min.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("график:", out)


def plot_rgbif_daily():
    import os
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    df = pd.read_csv("/home/padomir/trading/base/rgbif_daily.csv")
    df["date"] = pd.to_datetime(df["date"], format="%d.%m.%Y")
    df = df.dropna(subset=["close"]).sort_values("date").reset_index(drop=True)
    n = len(df)
    x = np.arange(n)
    up = df["close"].values >= df["open"].values
    colors = np.where(up, "seagreen", "firebrick")

    fig, (ax, axv, axo, axm, axoi) = plt.subplots(
        5, 1, figsize=(16, 14), sharex=True,
        gridspec_kw={"height_ratios": [3, 1, 1, 1, 1]})
    fig.suptitle(f"RGBIF, дневки — до {df['date'].iloc[-1]:%d.%m.%Y}")

    ax.vlines(x, df["low"], df["high"], color=colors, lw=0.8)
    for xi, r, c in zip(x, df.itertuples(), colors):
        b0, b1 = sorted((r.open, r.close))
        ax.add_patch(Rectangle((xi - 0.35, b0), 0.7,
                               max(b1 - b0, 0.001),
                               facecolor=c, edgecolor=c, lw=0.5))
    for wma, col in [(7, "darkorange"), (14, "slateblue")]:
        if n > wma:
            ax.plot(x, df["close"].rolling(wma).mean(), lw=1.2,
                    color=col, label=f"SMA {wma}")
    ax.legend(loc="upper right", fontsize=8)
    lastc = df["close"].iloc[-1]
    ax.axhline(lastc, ls="--", lw=0.8, color="gray")
    ax.annotate(f"{lastc:.3f}", (n - 1, lastc), xytext=(5, 0),
                textcoords="offset points", va="center", fontsize=9)
    ax.set_ylabel("цена")

    ap = "/home/padomir/trading/base/anchor_day.txt"
    anchor = max(n - 30, 0)
    if os.path.exists(ap):
        t = open(ap).read().strip()
        m = df["date"] >= parse_anchor(t)
        if m.any():
            anchor = int(m.idxmax())
        print("дневки: якорь задан вручную:", t)
    else:
        print("дневки: профиль за последние 30 дней")
    prof = df.iloc[anchor:]
    step = max(0.05, round((prof["high"].max() - prof["low"].min()) / 60, 2))
    lo0 = np.floor(prof["low"].min() / step) * step
    hi0 = np.ceil(prof["high"].max() / step) * step
    levels = np.arange(lo0, hi0 + step / 2, step)
    pv = np.zeros(len(levels))
    for r in prof.itertuples():
        k0 = int(round((r.low - lo0) / step))
        k1 = int(round((r.high - lo0) / step))
        span = max(k1 - k0, 1)
        pv[k0:k1 + 1] += r.vol / span
    pw = pv / pv.max() * n * 0.3
    poc = levels[int(np.argmax(pv))]
    ax.axhline(poc, ls="-", lw=1.4, color="tab:orange")
    ax.annotate(f"POC {poc:.3f}", (n - 1, poc), xytext=(5, 0),
                textcoords="offset points", va="center", fontsize=9,
                color="tab:orange")
    ax.barh(levels, -pw, left=n, height=step * 0.9,
            color="tab:blue", alpha=0.3)
    ax.axvline(anchor, ls="-", lw=1.6, color="tab:blue")

    axv.bar(x, df["vol"], color=colors, width=0.8)
    axv.set_ylabel("объём")

    obv = (np.sign(df["close"].diff().fillna(0)) * df["vol"]).cumsum()
    axo.plot(x, obv, color="mediumpurple", lw=1)
    axo.set_ylabel("OBV")

    tp = (df["high"] + df["low"] + df["close"]) / 3
    mf = tp * df["vol"]
    for wper, col, lw_ in [(7, "red", 2.2), (14, "tab:blue", 1.0)]:
        pos = mf.where(df["close"] > df["close"].shift(), 0.0).rolling(wper).sum()
        neg = mf.where(df["close"] < df["close"].shift(), 0.0).rolling(wper).sum()
        mfi = 100 - 100 / (1 + pos / neg.replace(0, np.nan))
        axm.plot(x, mfi, color=col, lw=lw_, label=f"MFI {wper}")
    axm.axhspan(0, 10, color="seagreen", alpha=0.18)
    axm.axhspan(90, 100, color="firebrick", alpha=0.18)
    axm.set_ylim(0, 100)
    axm.legend(loc="upper right", fontsize=8)
    axm.set_ylabel("MFI")

    axoi.plot(x, df["oi"], color="indianred", lw=1, marker=".", ms=3)
    axoi.annotate(f"OI {df['oi'].iloc[-1]:,.0f}".replace(",", " "),
                  (n - 1, df["oi"].iloc[-1]), xytext=(5, 0),
                  textcoords="offset points", va="center", fontsize=9,
                  color="indianred")
    axoi.set_ylabel("OI")

    dd = df["date"].dt.strftime("%d.%m").values
    ticks = list(range(0, n, 10))
    if ticks[-1] != n - 1: ticks.append(n - 1)
    ax.set_xticks(ticks)
    ax.set_xticklabels([dd[i] for i in ticks], rotation=0, fontsize=10)
    ax.yaxis.tick_right()
    ax.yaxis.set_label_position("right")
    ax.tick_params(labelbottom=True)
    axoi.tick_params(labelbottom=False)
    for a in (ax, axv, axo, axm, axoi):
        a.grid(True, color="#555555", alpha=0.8, lw=1.4)
    ax.set_xlim(-1, n + 6)

    fig.tight_layout()
    out = "/home/padomir/trading/charts/rgbif_daily.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, dpi=120)
    plt.close(fig)
    print(f"график: {out} (SMA 7/14, профиль от бара #{anchor})")


plot_rgbif_daily()


def plot_ofz_1h():
    df = pd.read_csv("/home/padomir/trading/base/ofz26238_1h.csv")
    df["dt"] = pd.to_datetime(df["dt"])
    tcol = "dt"
    df = df.dropna(subset=["close"]).reset_index(drop=True)
    n0 = len(df)
    df = df.iloc[max(n0 - 600, 0):].reset_index(drop=True)
    n = len(df)
    x = np.arange(n)
    print(f"1ч: окно {n} баров")

    ap = "/home/padomir/trading/base/anchor_1h.txt"
    if os.path.exists(ap):
        t = open(ap).read().strip()
        m = df[tcol] >= parse_anchor(t)
        anchor = int(m.idxmax()) if m.any() else 0
        print(f"якорь задан вручную: {t} -> бар {anchor}")
    else:
        anchor = max(n - 600, 0)
        print("профиль за последние 600 баров")
    prof = df.iloc[anchor:]

    fig, (ax, axv, axo) = plt.subplots(
        3, 1, figsize=(18, 11), sharex=True,
        gridspec_kw={"height_ratios": [3, 1, 1]})
    fig.suptitle(f"ОФЗ 26238, 1ч — до {df[tcol].iloc[-1]}")
    for a in (ax, axv, axo):
        a.grid(True, color="#555555", alpha=0.8, lw=1.4)

    _candles(ax, df, width=0.5)
    lastc = df["close"].iloc[-1]
    ax.axhline(lastc, ls="--", lw=0.8, color="gray")
    ax.annotate(f"{lastc:.3f}", (n - 1, lastc), xytext=(5, 0),
                textcoords="offset points", va="center", fontsize=9)
    ax.set_ylabel("цена")

    step = max(0.01, round((prof["high"].max() - prof["low"].min()) / 60, 2))
    lo0 = np.floor(prof["low"].min() / step) * step
    hi0 = np.ceil(prof["high"].max() / step) * step
    levels = np.arange(lo0, hi0 + step / 2, step)
    pv = np.zeros(len(levels))
    for r in prof.itertuples():
        k0 = int(round((r.low - lo0) / step))
        k1 = int(round((r.high - lo0) / step))
        span = max(k1 - k0, 1)
        pv[k0:k1 + 1] += r.vol / span
    pw = pv / pv.max() * n * 0.3
    poc = levels[int(np.argmax(pv))]
    ax.axhline(poc, ls="-", lw=1.4, color="tab:orange")
    ax.annotate(f"POC {poc:.3f}", (n - 1, poc), xytext=(5, 0),
                textcoords="offset points", va="center", fontsize=9,
                color="tab:orange")
    ax.barh(levels, -pw, left=n, height=step * 0.9,
            color="tab:blue", alpha=0.3)
    ax.axvline(anchor, ls="-", lw=1.6, color="tab:blue")
    ax.set_xlim(-1, n + 6)

    colors = np.where(df["close"] >= df["open"], "seagreen", "firebrick")
    axv.bar(x, df["vol"], color=colors, width=0.8)
    axv.set_ylabel("объём")

    axo.plot(x, _obv(df["close"], df["vol"]), color="mediumpurple", lw=1)
    axo.set_ylabel("OBV")

    labels = pd.to_datetime(df[tcol]).dt.strftime("%d.%m %H:%M")
    ticks = list(range(0, n, max(n // 12, 1)))
    ax.set_xticks(ticks)
    ax.set_xticklabels([labels.iloc[i] for i in ticks], rotation=45, fontsize=7)

    fig.tight_layout()
    out = os.path.join(CHART_DIR, "ofz26238_1h.png")
    fig.savefig(out, dpi=120)
    plt.close(fig)
    print(f"график: {out} (профиль от бара #{anchor})")
plot_ofz_1min(build_1min())
plot_ofz_1h()
