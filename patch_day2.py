path = "/home/padomir/trading/build.py"
src = open(path).read()

i = src.find("def plot_rgbif_daily")
if i == -1:
    print("старая функция не найдена, просто добавляю новую")
else:
    removed = src[i:]
    print("удаляю старую функцию:", removed.splitlines()[0][:50],
          f"({len(removed.splitlines())} строк до конца файла)")
    src = src[:i]

func = '''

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
    for wma, col in [(20, "darkorange"), (50, "slateblue")]:
        if n > wma:
            ax.plot(x, df["close"].rolling(wma).mean(), lw=1.2,
                    color=col, label=f"SMA {wma}")
    ax.legend(loc="upper right", fontsize=8)
    lastc = df["close"].iloc[-1]
    ax.axhline(lastc, ls="--", lw=0.8, color="gray")
    ax.annotate(f"{lastc:.3f}", (n - 1, lastc), xytext=(5, 0),
                textcoords="offset points", va="center", fontsize=9)
    ax.set_ylabel("цена")

    w = 20
    cc = df["close"].values
    anchor = 0
    for i in range(n - 1, w, -1):
        seg = cc[i - w:i + w + 1]
        if cc[i] >= seg.max() or cc[i] <= seg.min():
            anchor = i
            break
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
    ax.barh(levels, -pw, left=n, height=step * 0.9,
            color="tab:blue", alpha=0.3)
    ax.axvline(anchor, ls=":", lw=0.8, color="tab:blue")

    axv.bar(x, df["vol"], color=colors, width=0.8)
    axv.set_ylabel("объём")

    obv = (np.sign(df["close"].diff().fillna(0)) * df["vol"]).cumsum()
    axo.plot(x, obv, color="mediumpurple", lw=1)
    axo.set_ylabel("OBV")

    tp = (df["high"] + df["low"] + df["close"]) / 3
    mf = tp * df["vol"]
    for wper, col in [(7, "darkorange"), (14, "tab:blue")]:
        pos = mf.where(df["close"] > df["close"].shift(), 0.0).rolling(wper).sum()
        neg = mf.where(df["close"] < df["close"].shift(), 0.0).rolling(wper).sum()
        mfi = 100 - 100 / (1 + pos / neg.replace(0, np.nan))
        axm.plot(x, mfi, color=col, lw=1, label=f"MFI {wper}")
    axm.axhline(80, ls=":", lw=0.7, color="gray")
    axm.axhline(20, ls=":", lw=0.7, color="gray")
    axm.set_ylim(0, 100)
    axm.legend(loc="upper right", fontsize=8)
    axm.set_ylabel("MFI")

    axoi.plot(x, df["oi"], color="indianred", lw=1, marker=".", ms=3)
    axoi.annotate(f"OI {df['oi'].iloc[-1]:,.0f}".replace(",", " "),
                  (n - 1, df["oi"].iloc[-1]), xytext=(5, 0),
                  textcoords="offset points", va="center", fontsize=9,
                  color="indianred")
    axoi.set_ylabel("OI")

    dd = df["date"].dt.strftime("%d.%m.%y").values
    ticks = list(range(0, n, 10))
    ax.set_xticks(ticks)
    ax.set_xticklabels([dd[i] for i in ticks], rotation=45, fontsize=7)
    ax.set_xlim(-1, n + 6)

    fig.tight_layout()
    out = "/home/padomir/trading/charts/rgbif_daily.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.savefig(out, dpi=120)
    plt.close(fig)
    print(f"график: {out} (SMA 20/50, профиль от бара #{anchor})")
'''
src = src.rstrip() + "\n" + func + "\n\nplot_rgbif_daily()\n"
open(path, "w").write(src)
print("новая функция вставлена, вызов добавлен")
