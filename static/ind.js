// ind.js — показ/скрытие серий и панелей
function applyChecks() {
  if (!svSMA) return;
  svSMA.applyOptions({ visible: el('ckSMA').checked });
  svSMA50.applyOptions({ visible: el('ckSMA50').checked });
  svEMA.applyOptions({ visible: el('ckEMA').checked });
  svBBM.applyOptions({ visible: el('ckBB').checked });
  svBBU.applyOptions({ visible: el('ckBB').checked });
  svBBL.applyOptions({ visible: el('ckBB').checked });
  svVOL.applyOptions({ visible: el('ckVOL').checked });
  svOI.applyOptions({ visible: el('ckOI').checked && hasOIflag });
  svRSI.applyOptions({ visible: el('ckRSI').checked });
  el('panRSI').style.display = el('ckRSI').checked ? '' : 'none';
  svMACD.applyOptions({ visible: el('ckMACD').checked });
  svSIG.applyOptions({ visible: el('ckMACD').checked });
  svM.applyOptions({ visible: el('ckMACD').checked });
  el('panMACD').style.display = el('ckMACD').checked ? '' : 'none';
  svADX.applyOptions({ visible: el('ckADX').checked });
  svDIP.applyOptions({ visible: el('ckADX').checked });
  svDIN.applyOptions({ visible: el('ckADX').checked });
  el('panADX').style.display = el('ckADX').checked ? '' : 'none';
}

