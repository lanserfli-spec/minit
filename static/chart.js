let chart = null, candles = null, svSMA = null, svVOL = null, svOI = null;
let svRSI = null, svM = null, svMACD = null, svSIG = null;
let lastKey = "";
let drawMode = null;
let segStart = null;
let preview = null;
let selObj = null;

let cuts = [0.48, 0.65, 0.78, 0.89];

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

function adxVals(data, n) {
  if (data.length < 2 * n + 2) return [[], [], []];
  const pdm = [], ndm = [], tr = [];
  for (let i = 1; i < data.length; i++) {
    const up = data[i].h - data[i - 1].h;
    const dn = data[i - 1].l - data[i].l;
    pdm.push(up > dn && up > 0 ? up : 0);
    ndm.push(dn > up && dn > 0 ? dn : 0);
    tr.push(Math.max(data[i].h - data[i].l,
      Math.abs(data[i].h - data[i - 1].c), Math.abs(data[i].l - data[i - 1].c)));
  }
  let sP = 0, sN = 0, sT = 0;
  for (let i = 0; i < n; i++) { sP += pdm[i]; sN += ndm[i]; sT += tr[i]; }
  const res = [], resP = [], resN = [];
  for (let i = n; i < tr.length; i++) {
    sP = sP - sP / n + pdm[i];
    sN = sN - sN / n + ndm[i];
    sT = sT - sT / n + tr[i];
    const diP = 100 * sP / sT, diN = 100 * sN / sT;
    res.push({ i: i + 1, v: 100 * Math.abs(diP - diN) / ((diP + diN) || 1) });
    resP.push({ i: i + 1, v: diP });
    resN.push({ i: i + 1, v: diN });
  }
  if (res.length < n) return [[], [], []];
  let a = 0;
  for (let k = 0; k < n; k++) a += res[k].v;
  a /= n;
  const adx = [{ i: res[n - 1].i, v: a }];
  for (let k = n; k < res.length; k++) {
    a = (a * (n - 1) + res[k].v) / n;
    adx.push({ i: res[k].i, v: a });
  }
  return [adx, resP, resN];

}
function updateSeries(data) {
  const T = chart._T;
  candles.setData(data.map(d => ({ time: T(d), open: d.o, high: d.h, low: d.l, close: d.c })));
  svVOL.setData(data.map(d => ({ time: T(d), value: d.v,
    color: d.c >= d.o ? 'rgba(38,166,154,0.4)' : 'rgba(239,83,80,0.4)' })));
  const period = data.length >= 20 ? 20 : Math.max(3, Math.floor(data.length / 2));
  el('lblSMA').textContent = 'SMA ' + period;
  const sma = [];
  for (let i = period - 1; i < data.length; i++) {
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += data[j].c;
    sma.push({ time: T(data[i]), value: sum / period });
  }
  svSMA.setData(sma);
  if (data.length >= 50) {
    const s50 = [];
    let s = 0;
    for (let i = 0; i < data.length; i++) {
      s += data[i].c;
      if (i >= 50) s -= data[i - 50].c;
      if (i >= 49) s50.push({ time: T(data[i]), value: s / 50 });
    }
    svSMA50.setData(s50);
  } else svSMA50.setData([]);
  const e20 = ema(data.map(d => d.c), 20);
  svEMA.setData(e20.slice(19).map((v, i) => ({ time: T(data[i + 19]), value: v })));
  {
    const mb = [], ub = [], lb = [];
    for (let i = 19; i < data.length; i++) {
      let sum = 0;
      for (let j = i - 19; j <= i; j++) sum += data[j].c;
      const mid = sum / 20;
      let v = 0;
      for (let j = i - 19; j <= i; j++) v += (data[j].c - mid) * (data[j].c - mid);
      const sd = Math.sqrt(v / 20);
      mb.push({ time: T(data[i]), value: mid });
      ub.push({ time: T(data[i]), value: mid + 2 * sd });
      lb.push({ time: T(data[i]), value: mid - 2 * sd });
    }
    svBBM.setData(mb); svBBU.setData(ub); svBBL.setData(lb);
  }
  const [ax, dpx, dnx] = adxVals(data, 14);
  svADX.setData(ax.map(r => ({ time: T(data[r.i]), value: r.v })));
  svDIP.setData(dpx.map(r => ({ time: T(data[r.i]), value: r.v })));
  svDIN.setData(dnx.map(r => ({ time: T(data[r.i]), value: r.v })));
  const hasOI = data.some(d => d.oi > 0);
  svOI.applyOptions({ visible: hasOI });
  svOI.setData(data.map(d => ({ time: T(d), value: d.oi })));
  const rs = rsiVals(data, 14);
  svRSI.setData(rs);
  svRSI.applyOptions({ visible: rs.length > 0 });
  rsiLines.forEach(l => svRSI.removePriceLine(l));
  rsiLines = [];
  if (rs.length) {
    rsiLines.push(svRSI.createPriceLine({ price: 70, color: '#6b7280', lineWidth: 1, lineStyle: 3, axisLabelVisible: false, title: '' }));
    rsiLines.push(svRSI.createPriceLine({ price: 30, color: '#6b7280', lineWidth: 1, lineStyle: 3, axisLabelVisible: false, title: '' }));
  }
  if (data.length >= 35) {
    const closes = data.map(d => d.c);
    const e12 = ema(closes, 12), e26 = ema(closes, 26);
    const macd = closes.map((_, i) => ({ t: T(data[i]), v: e12[i] - e26[i] }));
    const sig = ema(macd.slice(25).map(x => x.v), 9);
    svMACD.setData(macd.slice(25).map((x, i) => ({ time: x.t, value: x.v })));
    svSIG.setData(macd.slice(25).map((x, i) => ({ time: x.t, value: sig[i] })));
    svM.setData(macd.slice(25).map((x, i) => ({ time: x.t, value: x.v - sig[i],
      color: x.v - sig[i] >= 0 ? 'rgba(38,166,154,0.5)' : 'rgba(239,83,80,0.5)' })));
    svMACD.applyOptions({ visible: true }); svSIG.applyOptions({ visible: true });
    svM.applyOptions({ visible: true });
  } else {
    svMACD.applyOptions({ visible: false }); svSIG.applyOptions({ visible: false });
    svM.applyOptions({ visible: false });
  }
  redrawHL(); redrawOv(); applyChecks();
}

