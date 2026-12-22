function el(id) { return document.getElementById(id); }
function sel(key, def) { const v = localStorage.getItem(key); return v === null ? def : v; }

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
}
function clearAll() {
  saveArr(hlKey(), []); saveArr(segKey(), []);
  redrawOv();
}
async function load(manual) {
  const inst = el('instSel').value;
  const tf = el('tfSel').value;
  const resp = await fetch('/api/quotes?inst=' + inst + '&tf=' + tf);
  const data = await resp.json();
  const intraday = tf !== 'D';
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
  el('props').style.display = 'flex';
  el('inP1').value = seg ? getSegs()[obj.i].p1 : getHL()[obj.i];
  el('spP2').style.display = seg ? '' : 'none';
  el('spT1').style.display = seg ? '' : 'none';
  el('spT2').style.display = seg ? '' : 'none';
  if (seg) {
    const s = getSegs()[obj.i];
    el('inP2').value = s.p2;
    el('inT1').value = fmtTime(s.t1);
    el('inT2').value = fmtTime(s.t2);
  }
}
function closeProps() { selObj = null; el('props').style.display = 'none'; redrawOv(); }
function applyProps() {
  if (!selObj) return;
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
  if (selObj.type === 'h') { const a = getHL(); a.splice(selObj.i, 1); saveArr(hlKey(), a); }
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

