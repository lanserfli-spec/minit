// draw.js — оверлей главного графика: уровни, отрезки, предпросмотр
function curKey() { return el('instSel').value + '|' + el('tfSel').value; }
function hlKey()  { return 'hl2|' + curKey(); }
function segKey() { return 'seg2|' + curKey(); }
function getHL()  { try { return JSON.parse(localStorage.getItem(hlKey()) || '[]'); } catch (e) { return []; } }
function getSegs(){ try { return JSON.parse(localStorage.getItem(segKey()) || '[]'); } catch (e) { return []; } }
function vlKey() { return 'vl2|' + curKey(); }
function getVL()  { try { return JSON.parse(localStorage.getItem(vlKey()) || '[]'); } catch (e) { return []; } }
function saveArr(k, arr) { localStorage.setItem(k, JSON.stringify(arr)); }
function vlKey() { return 'vl2|' + curKey(); }
function getVL()  { try { return JSON.parse(localStorage.getItem(vlKey()) || '[]'); } catch (e) { return []; } }

function distSeg(x, y, s) {
  const ts = chart.timeScale();
  const x1 = ts.timeToCoordinate(s.t1), y1 = candles.priceToCoordinate(s.p1);
  const x2 = ts.timeToCoordinate(s.t2), y2 = candles.priceToCoordinate(s.p2);
  if (x1 === null || y1 === null || x2 === null || y2 === null) return Infinity;
  const dx = x2 - x1, dy = y2 - y1;
  const L = dx * dx + dy * dy;
  let t = L === 0 ? 0 : ((x - x1) * dx + (y - y1) * dy) / L;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(x - (x1 + t * dx), y - (y1 + t * dy));
}

function drawSegLine(ctx, s, color, dashed) {
  const ts = chart.timeScale();
  const x1 = ts.timeToCoordinate(s.t1), y1 = candles.priceToCoordinate(s.p1);
  const x2 = ts.timeToCoordinate(s.t2), y2 = candles.priceToCoordinate(s.p2);
  if (x1 === null || y1 === null || x2 === null || y2 === null) return;
  ctx.strokeStyle = color; ctx.setLineDash(dashed ? [4, 4] : []);
  ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = color;
  [[x1, y1], [x2, y2]].forEach(([x, y]) => {
    ctx.beginPath(); ctx.arc(x, y, 3, 0, Math.PI * 2); ctx.fill();
  });
}
function redrawOv() {
  const cv = el('ov'), ctx = cv.getContext('2d');
  if (cv.width !== cv.clientWidth || cv.height !== cv.clientHeight) {
    cv.width = cv.clientWidth; cv.height = cv.clientHeight;
  }
  ctx.clearRect(0, 0, cv.width, cv.height);
  if (!chart || !candles) return;
  ctx.lineWidth = 2;
  getHL().forEach(p => {
    const y = candles.priceToCoordinate(p);
    if (y === null) return;
    ctx.strokeStyle = '#e06666'; ctx.setLineDash([6, 4]);
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(cv.width, y); ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = '#e06666'; ctx.font = '11px sans-serif';
    ctx.fillText(p, cv.width - 60, y - 4);
  });
  getVL().forEach(t => {
    const x = chart.timeScale().timeToCoordinate(t);
    if (x === null) return;
    ctx.strokeStyle = '#4aa3ff'; ctx.setLineDash([4, 4]);
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, cv.height); ctx.stroke();
    ctx.setLineDash([]);
  });
  const selIdx = (typeof selObj !== 'undefined' && selObj) ? selObj.i : -1;
  getSegs().forEach((s, i) => drawSegLine(ctx, s,
    i === selIdx ? '#ffffff' : '#f0b429', false));
  if (preview) drawSegLine(ctx, preview, '#ffffff', true);
  if (segStart) {
    const ts = chart.timeScale();
    const mx = ts.timeToCoordinate(segStart.t), my = candles.priceToCoordinate(segStart.p);
    if (mx !== null && my !== null) {
      ctx.fillStyle = '#ffffff';
      ctx.beginPath(); ctx.arc(mx, my, 4, 0, Math.PI * 2); ctx.fill();
    }
  }
  redrawVL();   // <-- вот эта строка
}
function redrawVL() {
  const mainW = el('ov').width - chart.priceScale('right').width();
  [['ovR', rsiChart], ['ovM', macdChart], ['ovA', adxChart]].forEach(([id, c]) => {
    const cv = el(id); if (!cv || !c) return;
    if (cv.width !== cv.clientWidth || cv.height !== cv.clientHeight) {
      cv.width = cv.clientWidth; cv.height = cv.clientHeight;
    }
    const ctx = cv.getContext('2d');
    ctx.clearRect(0, 0, cv.width, cv.height);
    if (!getVL().length) return;
    const pw = cv.width - c.priceScale('right').width();
    const k = (pw > 0 && mainW > 0) ? mainW / pw : 1;
    ctx.lineWidth = 1;
    getVL().forEach(t => {
      let x = c.timeScale().timeToCoordinate(t);
      if (x === null) return;
      x = Math.round(x * k);
      ctx.strokeStyle = '#4aa3ff'; ctx.setLineDash([4, 4]);
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, cv.height); ctx.stroke();
      ctx.setLineDash([]);
    });
  });
}
