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
  redrawHL(); redrawOv();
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
    chart.timeScale().fitContent();
    lastKey = key;
  }
}

el('instSel').addEventListener('change', () => { localStorage.setItem('inst', el('instSel').value); fillTf(); lastKey = ""; load(); });
el('tfSel').addEventListener('change', () => { localStorage.setItem('tf', el('tfSel').value); lastKey = ""; load(); });
['ckSMA', 'ckSMA50', 'ckEMA', 'ckBB', 'ckVOL', 'ckOI', 'ckRSI', 'ckMACD', 'ckADX', 'ckPANE'].forEach(id => {
  el(id).checked = sel(id, ['ckSMA', 'ckVOL', 'ckPANE'].includes(id) ? '1' : '0') === '1';
  el(id).addEventListener('change', () => { localStorage.setItem(id, el(id).checked ? '1' : '0'); applyChecks(); redrawOv(); });
});
el('indBtn').addEventListener('click', e => { e.stopPropagation(); el('wlPanel').classList.remove('open'); el('indPanel').classList.toggle('open'); });
document.addEventListener('click', e => { if (!el('indPanel').contains(e.target)) el('indPanel').classList.remove('open'); });
function pickInst(k, tf) {
  const instChanged = el('instSel').value !== k;
  if (instChanged) { el('instSel').value = k; localStorage.setItem('inst', k); fillTf(); }
  if (tf !== undefined) { el('tfSel').value = tf; localStorage.setItem('tf', tf); }
  if (instChanged) el('instSel').dispatchEvent(new Event('change'));
  else el('tfSel').dispatchEvent(new Event('change'));
  buildWatchlist();
  el('wlPanel').classList.remove('open');
}
function buildWatchlist() {
  const list = el('wlPanel');
  const cur = el('instSel').value;
  list.innerHTML = Object.keys(INSTRUMENTS).map(k =>
    '<div class="wl-item' + (k === cur ? ' active' : '') + '">' +
    '<div class="wl-row">' +
    '<span class="wl-name" data-inst="' + k + '">' + INSTRUMENTS[k].label + '</span>' +
    '<span class="wl-tfs">' + INSTRUMENTS[k].timeframes.map(tf =>
      '<span class="wl-tf" data-inst="' + k + '" data-tf="' + tf[0] + '">' + tf[0] + '</span>').join('') +
    '</span></div></div>').join('');
  list.querySelectorAll('.wl-item').forEach(item => {
    const k = item.querySelector('.wl-name').dataset.inst;
    item.onclick = () => { if (el('instSel').value !== k) pickInst(k); };
    item.querySelectorAll('.wl-tf').forEach(btn => {
      btn.onclick = e => { e.stopPropagation(); pickInst(k, btn.dataset.tf); };
    });
  });
}
el('instSel').addEventListener('change', buildWatchlist);
el('wlBtn').addEventListener('click', e => { e.stopPropagation(); el('indPanel').classList.remove('open'); el('wlPanel').classList.toggle('open'); });
document.addEventListener('click', e => { if (!el('wlPanel').contains(e.target)) el('wlPanel').classList.remove('open'); });
setInterval(redrawOv, 400);

fillInst();
fillTf();
buildWatchlist();
load();
