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
