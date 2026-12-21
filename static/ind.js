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

let rsiLines = [];

function applyChecks() {
  if (!svSMA) return;
  svSMA.applyOptions({ visible: el('ckSMA').checked });
  svVOL.applyOptions({ visible: el('ckVOL').checked });
  svOI.applyOptions({ visible: el('ckOI').checked });
  svRSI.applyOptions({ visible: el('ckRSI').checked });
  svMACD.applyOptions({ visible: el('ckMACD').checked });
  svSIG.applyOptions({ visible: el('ckMACD').checked });
  svM.applyOptions({ visible: el('ckMACD').checked });
  svSMA50.applyOptions({ visible: el('ckSMA50').checked });
  svEMA.applyOptions({ visible: el('ckEMA').checked });
  svBBM.applyOptions({ visible: el('ckBB').checked });
  svBBU.applyOptions({ visible: el('ckBB').checked });
  svBBL.applyOptions({ visible: el('ckBB').checked });
  svADX.applyOptions({ visible: el('ckADX').checked });
  svDIP.applyOptions({ visible: el('ckADX').checked });
  svDIN.applyOptions({ visible: el('ckADX').checked });

}

