function saveCuts() { localStorage.setItem('cuts', JSON.stringify(cuts)); }
function resetCuts() { cuts = [0.48, 0.65, 0.78, 0.89]; saveCuts(); applyCuts(); redrawOv(); }
function applyCuts() {
  if (!chart) return;
  chart.priceScale('right').applyOptions({ scaleMargins: { top: 0.05, bottom: 1 - cuts[0] } });
  svM.priceScale().applyOptions({ scaleMargins: { top: cuts[0], bottom: 1 - cuts[1] } });
  svRSI.priceScale().applyOptions({ scaleMargins: { top: cuts[1], bottom: 1 - cuts[2] } });
  svVOL.priceScale().applyOptions({ scaleMargins: { top: cuts[2], bottom: 1 - cuts[3] } });
  svOI.priceScale().applyOptions({ scaleMargins: { top: cuts[3], bottom: 0.02 } });
}
function hlKey() { return 'hl_' + el('instSel').value + '|' + el('tfSel').value; }
function segKey() { return 'seg_' + el('instSel').value + '|' + el('tfSel').value; }
function getArr(k) {
  try { return JSON.parse(localStorage.getItem(k) || '[]'); } catch (e) { return []; }
}
function getHL() {
  let a = getArr(hlKey());
  if (!a.length) {
    const old = getArr('lines_' + el('instSel').value + '|' + el('tfSel').value);
    if (old.length) { saveArr(hlKey(), old); a = old; }
  }
  return a;
}
function getSegs() { return getArr(segKey()); }
function saveArr(k, a) { localStorage.setItem(k, JSON.stringify(a)); }

function fmtTime(t) {
  if (typeof t === 'string') return t;
  const d = new Date(t * 1000);
  const p = n => (n < 10 ? '0' : '') + n;
  return d.getUTCFullYear() + '-' + p(d.getUTCMonth() + 1) + '-' + p(d.getUTCDate()) +
         ' ' + p(d.getUTCHours()) + ':' + p(d.getUTCMinutes());
}
function parseTime(str) {
  str = (str || '').trim();
  let m = str.match(/^(\\d{4})-(\\d{2})-(\\d{2})[ T]?(\\d{2}):(\\d{2})?$/);
  if (!m) m = str.match(/^(\\d{2})\\.(\\d{2})\\.(\\d{4})[ T]?(\\d{2}):(\\d{2})?$/);
  if (!m) return null;
  let y, mo, d, hh = 0, mm = 0;
  if (m.length === 6) { y = +m[1]; mo = +m[2]; d = +m[3]; hh = +(m[4] || 0); mm = +(m[5] || 0); }
  else { d = +m[1]; mo = +m[2]; y = +m[3]; hh = +(m[4] || 0); mm = +(m[5] || 0); }
  const epoch = Date.UTC(y, mo - 1, d, hh, mm) / 1000;
  if (isNaN(epoch)) return null;
  return el('tfSel').value === 'D'
    ? y + '-' + (mo < 10 ? '0' : '') + mo + '-' + (d < 10 ? '0' : '') + d
    : epoch;
}

function redrawHL() {
  if (!candles) return;
  (candles._pl || []).forEach(l => candles.removePriceLine(l));
  candles._pl = getHL().map((p, i) => candles.createPriceLine({
    price: p, color: i === (selObj && selObj.type === 'h' ? selObj.i : -1) ? '#ffffff' : '#f0b429',
    lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: '',
  }));
}
function distSeg(x, y, s) {
  const ts = chart.timeScale();
  const x1 = ts.timeToCoordinate(s.t1), x2 = ts.timeToCoordinate(s.t2);
  const y1 = candles.priceToCoordinate(s.p1), y2 = candles.priceToCoordinate(s.p2);
  if (x1 === null || x2 === null || y1 === null || y2 === null) return Infinity;
  const dx = x2 - x1, dy = y2 - y1;
  const len2 = dx * dx + dy * dy;
  let t = len2 ? ((x - x1) * dx + (y - y1) * dy) / len2 : 0;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(x - (x1 + t * dx), y - (y1 + t * dy));
}
function redrawOv() {
  const cv = el('ov'), ctx = cv.getContext('2d');
  if (cv.width !== cv.clientWidth || cv.height !== cv.clientHeight) {
    cv.width = cv.clientWidth; cv.height = cv.clientHeight;
  }
  ctx.clearRect(0, 0, cv.width, cv.height);
  if (!chart || !candles) return;
  if (el('ckPANE').checked) {
    const H = cv.height;
    cuts.forEach(c => {
      const y = H * c;
      ctx.strokeStyle = '#3a4150'; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(cv.width, y); ctx.stroke();
    });
  }
  const ts = chart.timeScale();
  ctx.lineWidth = 2;
  getSegs().forEach((s, i) => drawSegLine(ctx, ts, s,
    i === (selObj && selObj.type === 's' ? selObj.i : -1) ? '#ffffff' : '#f0b429', false));
  if (preview) drawSegLine(ctx, ts, preview, '#ffffff', true);
  if (segStart) {
  const mx = ts.timeToCoordinate(segStart.t), my = candles.priceToCoordinate(segStart.p);
  if (mx !== null && my !== null) {
    ctx.fillStyle = '#ffffff';
    ctx.beginPath(); ctx.arc(mx, my, 4, 0, Math.PI * 2); ctx.fill();
  }
}

}
function drawSegLine(ctx, ts, s, color, dashed) {
  const x1 = ts.timeToCoordinate(s.t1), x2 = ts.timeToCoordinate(s.t2);
  const y1 = candles.priceToCoordinate(s.p1), y2 = candles.priceToCoordinate(s.p2);
  if (x1 === null || x2 === null || y1 === null || y2 === null) return;
  ctx.strokeStyle = color;
  ctx.setLineDash(dashed ? [5, 5] : []);
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  ctx.setLineDash([]);
}

function openProps(obj) {
  selObj = obj;
  const isH = obj.type === 'h';
  el('inP1').value = isH ? getHL()[obj.i] : getSegs()[obj.i].p1;
  el('inP2').value = isH ? '' : getSegs()[obj.i].p2;
  el('inT1').value = isH ? '' : fmtTime(getSegs()[obj.i].t1);
  el('inT2').value = isH ? '' : fmtTime(getSegs()[obj.i].t2);
  el('spP2').style.display = isH ? 'none' : '';
  el('spT1').style.display = isH ? 'none' : '';
  el('spT2').style.display = isH ? 'none' : '';
  el('props').style.display = 'flex';
}
function closeProps() { selObj = null; el('props').style.display = 'none'; redrawHL(); redrawOv(); }
function applyProps() {
  if (!selObj) return;
  if (selObj.type === 'h') {
    const arr = getHL();
    const p = parseFloat(el('inP1').value);
    if (isFinite(p)) { arr[selObj.i] = p; saveArr(hlKey(), arr); }
  } else {
    const arr = getSegs(), s = arr[selObj.i];
    const p1 = parseFloat(el('inP1').value), p2 = parseFloat(el('inP2').value);
    const t1 = parseTime(el('inT1').value), t2 = parseTime(el('inT2').value);
    if (isFinite(p1)) s.p1 = p1;
    if (isFinite(p2)) s.p2 = p2;
    if (t1 !== null) s.t1 = t1;
    if (t2 !== null) s.t2 = t2;
    saveArr(segKey(), arr);
  }
  closeProps();
}
function delSel() {
  if (!selObj) return;
  const k = selObj.type === 'h' ? hlKey() : segKey();
  const arr = getArr(k); arr.splice(selObj.i, 1); saveArr(k, arr);
  closeProps();
}
