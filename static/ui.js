var gdata = [];
function el(id) { return document.getElementById(id); }
function sel(key, def) { const v = localStorage.getItem(key); return v === null ? def : v; }
window.addEventListener('error', e =>
console.warn('[МиниТ]', e.message, 'строка', e.lineno, e.filename));

function fillInst() {
  const cur = sel('inst', 'rgbif');
  el('instSel').innerHTML = Object.keys(INSTRUMENTS).map(k =>
    '<option value="' + k + '"' + (k === cur ? ' selected' : '') + '>' +
    INSTRUMENTS[k].label + '</option>').join('');
}
function fillTf() {
  const tfs = INSTRUMENTS[el('instSel').value].timeframes;
  const want = sel('tf', tfs[0][0]);
  const use = tfs.some(x => x[0] === want) ? want : tfs[0][0];
  el('tfSel').innerHTML = tfs.map(x =>
    '<option value="' + x[0] + '"' + (x[0] === use ? ' selected' : '') + '>' + x[1] + '</option>').join('');
}

function setMode(m) {
  drawMode = (drawMode === m) ? null : m;
  segStart = null; preview = null; closeProps();
  el('btnH').textContent = 'Горизонталь';
  el('btnS').textContent = 'Отрезок';
  el('btnH').classList.toggle('on', drawMode === 'h');
  el('btnS').classList.toggle('on', drawMode === 's');
  el('btnV').textContent = 'Вертикаль';
  el('btnV').classList.toggle('on', drawMode === 'v');
}
function clearAll() {
  saveArr(hlKey(), []); saveArr(segKey(), []); saveArr(vlKey(), []);
  redrawOv();
}
async function load(manual) {
  const inst = el('instSel').value;
  const tf = el('tfSel').value;
  const resp = await fetch('/api/quotes?inst=' + inst + '&tf=' + tf);
   const data = trimBars(await resp.json());
  gdata = data;
  const intraday = ['D', '2D', 'W', 'M'].indexOf(tf) < 0;
  const key = inst + '|' + tf;
  segStart = null; preview = null;
  if (chart && key === lastKey) {
    updateSeries(data);
  } else {
    makeChart(intraday);
    updateSeries(data);
    fitAll();
    lastKey = key;
  }
}
function openProps(obj) {
  selObj = obj;
  const seg = obj.type === 's';
  const vln = obj.type === 'v';
  el('props').style.display = 'flex';
  el('inP1').value = seg ? getSegs()[obj.i].p1 : (vln ? '' : getHL()[obj.i]);
  el('spP2').style.display = seg ? '' : 'none';
  el('spT1').style.display = (seg || vln) ? '' : 'none';
  el('spT2').style.display = seg ? '' : 'none';
  if (seg) {
    const s = getSegs()[obj.i];
    el('inP2').value = s.p2;
    el('inT1').value = fmtTime(s.t1);
    el('inT2').value = fmtTime(s.t2);
  }
  if (vln) el('inT1').value = fmtTime(getVL()[obj.i]);
}
function closeProps() { selObj = null; el('props').style.display = 'none'; redrawOv(); }
function applyProps() {
  if (!selObj) return;
  if (selObj.type === 'v') {
    const t = toTime(el('inT1').value);
    if (t !== null) { const arr = getVL(); arr[selObj.i] = t; saveArr(vlKey(), arr); }
    closeProps(); return;
  }
  const p1 = parseFloat(el('inP1').value);
  if (selObj.type === 'h') {
    if (!isNaN(p1)) {
      const arr = getHL();
      arr[selObj.i] = Math.round(p1 * 10000) / 10000;
      saveArr(hlKey(), arr);
    }
  } else {
    const arr = getSegs(); const s = arr[selObj.i]; if (!s) return;
    const p2 = parseFloat(el('inP2').value);
    if (!isNaN(p1)) s.p1 = Math.round(p1 * 10000) / 10000;
    if (!isNaN(p2)) s.p2 = Math.round(p2 * 10000) / 10000;
    const t1 = toTime(el('inT1').value), t2 = toTime(el('inT2').value);
    if (t1 !== null) s.t1 = t1;
    if (t2 !== null) s.t2 = t2;
    saveArr(segKey(), arr);
  }
  closeProps();
}
function delSel() {
  if (!selObj) return;
  if (selObj.type === 'v') { const a = getVL(); a.splice(selObj.i, 1); saveArr(vlKey(), a); }
  else if (selObj.type === 'h') { const a = getHL(); a.splice(selObj.i, 1); saveArr(hlKey(), a); }
  else { const a = getSegs(); a.splice(selObj.i, 1); saveArr(segKey(), a); }
  closeProps();
}
function toTime(s) {
  s = (s || '').trim(); if (!s) return null;
  if (el('tfSel').value === 'D') {
    if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
    const d = Date.parse(s);
    return isNaN(d) ? null : new Date(d).toISOString().slice(0, 10);
  }
  if (/^\d+$/.test(s)) return parseInt(s, 10);
  const d = Date.parse(s.replace(' ', 'T') + 'Z');
  return isNaN(d) ? null : Math.floor(d / 1000);
}
function fmtTime(t) {
  if (typeof t === 'string') return t;
  const d = new Date(t * 1000);
  const p = n => String(n).padStart(2, '0');
  return d.getUTCFullYear() + '-' + p(d.getUTCMonth() + 1) + '-' + p(d.getUTCDate()) +
         ' ' + p(d.getUTCHours()) + ':' + p(d.getUTCMinutes());
}

async function sendFb() {
  const msg = el('fbMsg').value.trim();
  if (!msg) { el('fbOk').textContent = 'напишите сообщение'; return; }
  try {
    const r = await fetch('/feedback', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ msg: msg, trap: el('fbTrap').value, email: el('fbMail').value })
    });
    const j = await r.json();
    el('fbOk').textContent = j.ok ? 'отправлено, спасибо!' : (j.err || 'ошибка');
    if (j.ok) el('fbMsg').value = '';
  } catch (e) { el('fbOk').textContent = 'ошибка сети'; }
}

el('instSel').addEventListener('change', () => { localStorage.setItem('inst', el('instSel').value); fillTf(); lastKey = ""; load(); });
el('tfSel').addEventListener('change', () => { localStorage.setItem('tf', el('tfSel').value); lastKey = ""; load(); });
['ckSMA', 'ckSMA50', 'ckEMA', 'ckBB', 'ckVOL', 'ckOI', 'ckRSI', 'ckMACD', 'ckADX'].forEach(id => {
  el(id).checked = sel(id, ['ckSMA', 'ckVOL'].includes(id) ? '1' : '0') === '1';
  el(id).addEventListener('change', () => { localStorage.setItem(id, el(id).checked ? '1' : '0'); applyChecks(); redrawOv(); });
});
el('indBtn').addEventListener('click', () => el('indPanel').classList.toggle('open'));
el('wlBtn').addEventListener('click', () => { renderWl(); el('wlPanel').classList.toggle('open'); });
el('wlPanel').addEventListener('click', e => {
  const t = e.target.closest('.wl-tf');
  const it = t ? t.closest('.wl-item') : e.target.closest('.wl-item');
  if (!it) return;
  if (t) { localStorage.setItem('inst', t.dataset.inst); localStorage.setItem('tf', t.dataset.tf); }
  else localStorage.setItem('inst', it.dataset.inst);
  fillInst(); fillTf(); lastKey = ""; load(); renderWl();
});
function renderWl() {
  const cur = el('instSel').value, tf = el('tfSel').value;
  el('wlPanel').innerHTML = Object.keys(INSTRUMENTS).map(k => {
    const i = INSTRUMENTS[k];
    return '<div class="wl-item' + (k === cur ? ' active' : '') + '" data-inst="' + k + '">' +
      '<span class="wl-name">' + i.label + '</span><span class="wl-tfs">' +
      i.timeframes.map(x => '<span class="wl-tf' + (k === cur && x[0] === tf ? ' active' : '') +
        '" data-inst="' + k + '" data-tf="' + x[0] + '">' + x[0] + '</span>').join('') +
      '</span></div>';
  }).join('');
}

fillInst(); fillTf(); renderWl(); load();
// === Этап 2: чипы индикаторов ===
const CHIP_DEFS = [
  { id: 'RSI',  label: 'RSI',  color: '#b48ce0' },
  { id: 'MACD', label: 'MACD', color: '#4aa3ff' },
  { id: 'ADX',  label: 'ADX',  color: '#26c6da' }
];
const PANCHART = { RSI: 'rsiChart', MACD: 'macdChart', ADX: 'adxChart' };
const PANDIV   = { RSI: 'panRSI',   MACD: 'panMACD',   ADX: 'panADX'   };

function setChipVal(id, t) {
  const e = document.getElementById(id);
  if (e) e.textContent = t;
}

function setPan(id, on) {
  const pd = el(PANDIV[id]);
  if (!pd) return;
  pd.style.display = on ? '' : 'none';
  const cb = document.getElementById('chk' + id);
  if (cb && cb.checked !== on) cb.checked = on;
  layoutTimeAxis();
}

function layoutTimeAxis() {
  let last = null;
  Object.keys(PANCHART).forEach(id => {
    const pd = el(PANDIV[id]);
    if (pd && pd.style.display !== 'none') last = id;
  });
  Object.keys(PANCHART).forEach(id => {
    const c = window[PANCHART[id]], pd = el(PANDIV[id]);
    if (!c || !pd) return;
    c.applyOptions({ timeScale: { visible: pd.style.display !== 'none' && id === last } });
  });
}
function chipFields(id) {
  if (id === 'RSI')  return '<label>период</label><input type="number" id="perRSI" min="2" max="200" value="' + RSI_N + '">';
  if (id === 'ADX')  return '<label>период</label><input type="number" id="perADX" min="2" max="200" value="' + ADX_N + '">';
  if (id === 'MACD') return '<label>быстрый</label><input type="number" id="perMF" min="1" max="100" value="' + MACD_F + '">' +
    '<label>медленный</label><input type="number" id="perMS" min="2" max="200" value="' + MACD_S + '">' +
    '<label>сигнал</label><input type="number" id="perMG" min="1" max="100" value="' + MACD_G + '">';
  return '';
}

function initChipSettings() {
  if (typeof RSI_N === 'undefined') return;   // chart.js ещё не загрузился — не крашимся
  CHIP_DEFS.forEach(d => {
    const c = document.getElementById('chip' + d.id);
    if (!c) return;
    const setBox = c.querySelector('.set');
    setBox.insertAdjacentHTML('beforeend',
      chipFields(d.id) +
      '<input type="color" id="col' + d.id + '" value="' + d.color + '" title="Цвет линии">');
    setBox.querySelectorAll('input[type=number]').forEach(inp => {
      inp.addEventListener('change', () => {
        const v = Math.max(+inp.min, Math.min(+inp.max, parseInt(inp.value, 10) || 0));
        if (!v) return;
        inp.value = v;
        if (inp.id === 'perRSI') RSI_N = v;
        if (inp.id === 'perADX') ADX_N = v;
        if (inp.id === 'perMF')  MACD_F = v;
        if (inp.id === 'perMS')  MACD_S = v;
        if (inp.id === 'perMG')  MACD_G = v;
        updateSeries();
        saveChipState();
      });
    });
    const col = setBox.querySelector('input[type=color]');
    col.addEventListener('input', () => {
      const dot = c.querySelector('.dot');
      dot.style.background = col.value;
      if (d.id === 'RSI'  && svRSI)  svRSI.applyOptions({ color: col.value });
      if (d.id === 'MACD' && svMACD) svMACD.applyOptions({ color: col.value });
      if (d.id === 'ADX'  && svADX)  svADX.applyOptions({ color: col.value });
      redrawOv();
      saveChipState();
    });
  });
}

function buildChips() {
  const box = el('chips');
  if (!box) return;
  CHIP_DEFS.forEach(d => {
    const c = document.createElement('div');
    c.className = 'chip on';
    c.id = 'chip' + d.id;
    c.innerHTML =
      '<input type="checkbox" id="chipEn' + d.id + '" checked>' +
      '<span class="dot" style="background:' + d.color + '"></span>' +
      '<b>' + d.label + '</b>' +
      '<span class="val" id="val' + d.id + '">—</span>' +
      '<span class="set"></span>';
    box.appendChild(c);
    const cb = c.querySelector('input[type=checkbox]');
    cb.addEventListener('change', () => {
      c.classList.toggle('on', cb.checked);
      setPan(d.id, cb.checked);
      saveChipState();
    });
    c.addEventListener('click', e => {
      if (e.target.tagName === 'INPUT') return;
      c.classList.toggle('open');
    });
  });
}

buildChips();
initChipSettings();

buildChips();

const chipsBox = el('chips');
if (chipsBox) chipsBox.addEventListener('wheel', e => {
  if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) {
    chipsBox.scrollLeft += e.deltaY;
    e.preventDefault();
  }
}, { passive: false });

// === Этап 3: сохранение настроек ===
function chipColors() {
  const o = {};
  CHIP_DEFS.forEach(d => {
    const inp = document.getElementById('col' + d.id);
    o[d.id] = inp ? inp.value : d.color;
  });
  return o;
}

function saveChipState() {
  const on = {};
  CHIP_DEFS.forEach(d => {
    const cb = document.getElementById('chipEn' + d.id);
    on[d.id] = cb ? cb.checked : true;
  });
  const box = el('chips'), btn = el('btnBar');
  const st = {
    RSI_N, ADX_N, MACD_F, MACD_S, MACD_G,
    colors: chipColors(), on: on,
    barOpen: box && btn ? box.style.display !== 'none' : true
  };
  localStorage.setItem('minit_inds', JSON.stringify(st));
}

function toggleChips() {
  const b = el('chips');
  const closed = b.style.display === 'none';
  b.style.display = closed ? 'flex' : 'none';
  el('btnBar').textContent = closed ? '▸' : '▾';
  if (typeof saveChipState === 'function') saveChipState();
}

(function restoreChipState() {
  let st = null;
  try { st = JSON.parse(localStorage.getItem('minit_inds') || 'null'); } catch (e) {}
  if (!st) return;
  CHIP_DEFS.forEach(d => {
    const c = document.getElementById('chip' + d.id);
    if (!c) return;
    // цвет точки и линии
    const col = st.colors && st.colors[d.id];
    if (col) {
      c.querySelector('.dot').style.background = col;
      const inp = document.getElementById('col' + d.id);
      if (inp) inp.value = col;
      if (d.id === 'RSI'  && typeof svRSI  !== 'undefined' && svRSI)  svRSI.applyOptions({ color: col });
      if (d.id === 'MACD' && typeof svMACD !== 'undefined' && svMACD) svMACD.applyOptions({ color: col });
      if (d.id === 'ADX'  && typeof svADX  !== 'undefined' && svADX)  svADX.applyOptions({ color: col });
    }
    // вкл/выкл панели
    const on = !st.on || st.on[d.id] !== false;
    const cb = document.getElementById('chipEn' + d.id);
    if (cb) cb.checked = on;
    c.classList.toggle('on', on);
    setPan(d.id, on);
  });
  // свёрнута ли полоса
  const box = el('chips'), btn = el('btnBar');
  if (box && btn && st.barOpen === false) {
    box.style.display = 'none';
    btn.textContent = '▸';
  }
})();
// === Этап 4: живое обновление ===
async function liveTick() {
  try {
    if (document.hidden || !gdata.length) return;
    const inst = el('instSel').value;
    const tf = el('tfSel').value;
    const key = inst + '|' + tf;
    if (key !== lastKey) return;
    const fromT = gdata[gdata.length - 1].t;
    const resp = await fetch('/api/quotes?inst=' + inst + '&tf=' + tf + '&from=' + fromT);
    const fresh = await resp.json();
    if (!fresh.length) return;
    if (fresh[0].t === gdata[gdata.length - 1].t) {
      gdata[gdata.length - 1] = fresh[0];      // доросшая последняя свеча — заменяем
      if (fresh.length === 1) { updateSeries(gdata); checkAlerts(); return; }
      fresh.shift();
    }
    gdata = trimBars(gdata.concat(fresh));
    updateSeries(gdata);
    checkAlerts();
  } catch (e) {}
}
let prevPx = null;
let actx = null;
function alertBeep() {
  try {
    if (!actx) actx = new (window.AudioContext || window.webkitAudioContext)();
    const o = actx.createOscillator(), g = actx.createGain();
    o.frequency.value = 880;
    o.connect(g); g.connect(actx.destination);
    g.gain.setValueAtTime(0.3, actx.currentTime);
    g.gain.exponentialRampToValueAtTime(0.001, actx.currentTime + 0.6);
    o.start(); o.stop(actx.currentTime + 0.6);
  } catch (e) {}
}
function alertToast(msg) {
  let t = document.getElementById('alertToast');
  if (!t) {
    t = document.createElement('div');
    t.id = 'alertToast';
    t.style.cssText = 'position:fixed;top:14px;right:14px;z-index:9999;display:none;' +
      'background:#4a2c2c;color:#ffd9d9;padding:10px 14px;border-radius:8px;' +
      'font:13px sans-serif;box-shadow:0 2px 10px rgba(0,0,0,.5);max-width:340px';
    document.body.appendChild(t);
  }
  t.textContent = msg;
  t.style.display = 'block';
  clearTimeout(alertToast._tm);
  alertToast._tm = setTimeout(function() { t.style.display = 'none'; }, 6000);
}
function checkAlerts() {
  try {
    if (!gdata.length) return;
    const b = gdata[gdata.length - 1];
    const price = b.c;
    const hi = b.h, lo = b.l;
    const hls = getHL();
    if (prevPx === null || !hls.length) { prevPx = price; return; }
    const fKey = 'alertFired|' + curKey();
    const fired = JSON.parse(localStorage.getItem(fKey) || '{}');
    let changed = false;
    hls.forEach(function(lv) {
      if (typeof lv !== 'number' || !isFinite(lv)) return;
      const k = String(lv);
      const crossed =
        (prevPx < lv && hi >= lv) ||   // подходили снизу — тень или закрытие дотянулись
        (prevPx > lv && lo <= lv);     // подходили сверху — тень или закрытие дотянулись
      if (crossed && !fired[k]) {
        fired[k] = Date.now();
        changed = true;
        alertBeep();
        alertToast('Алерт: касание уровня ' + lv + ' (цена ' + price + ')');
      } else if (!crossed && Math.abs(price - lv) > price * 0.0005 && fired[k]) {
        delete fired[k];
        changed = true;
      }
    });
    if (changed) localStorage.setItem(fKey, JSON.stringify(fired));
    prevPx = price;
  } catch (e) {}
}
setInterval(liveTick, 5000);
function trimBars(arr) {
  const sel = el('barsSel');
  if (!sel) return arr;
  const n = parseInt(sel.value, 10);
  return n ? arr.slice(-n) : arr;
}


// === Кнопка вкл/выкл подкачки ===
function setPwr(on) {
  const b = el('pwrBtn');
  b.style.background = on ? '#2e7d32' : '#b71c1c';
  b.style.color = '#fff';
  b.title = on ? 'Выключить выход в интернет и подкачку' : 'Включить подкачку данных';
}
el('pwrBtn').addEventListener('click', async () => {
  const d = await (await fetch('/uptoggle', {method: 'POST'})).json();
  setPwr(d.on);
});
fetch('/upstatus').then(r => r.json()).then(d => setPwr(d.on));

// === Снимок графика: каждый слой рисуем на своём месте без растяжения ===
function saveShot() {
  const pans = Array.from(document.querySelectorAll('#live .pan'));
  if (!pans.length) return;
  const parts = []; let totalH = 0;
  pans.forEach(p => {
    const w = p.offsetWidth, h = p.offsetHeight;
    if (!w || !h) return;
    const c = document.createElement('canvas');
    c.width = w; c.height = h;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, w, h);
    const pr = p.getBoundingClientRect();
    p.querySelectorAll('canvas').forEach(cv => {
      const r = cv.getBoundingClientRect();
      if (!cv.width || !cv.height || r.width < 1 || r.height < 1) return;
      ctx.drawImage(cv, 0, 0, cv.width, cv.height,
                    r.left - pr.left, r.top - pr.top, r.width, r.height);
    });
    parts.push(c);
    totalH += h + 4;
  });
  if (!parts.length) return;
  const out = document.createElement('canvas');
  out.width = parts[0].width; out.height = totalH;
  const octx = out.getContext('2d');
  octx.fillStyle = '#ffffff';
  octx.fillRect(0, 0, out.width, out.height);
  let y = 0;
  parts.forEach(c => { octx.drawImage(c, 0, y); y += c.height + 4; });
  fetch('/save_shot', {method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({img: out.toDataURL('image/png')})})
    .then(r => r.json())
    .then(d => { if (!d.ok) console.warn('[МиниТ] снимок не сохранён'); })
    .catch(e => console.warn('[МиниТ]', e.message));
}
