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

  
