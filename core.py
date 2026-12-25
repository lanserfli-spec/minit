import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
from flask import Flask, send_from_directory, jsonify, request, redirect
import calendar, csv, glob, json, os, subprocess
from collections import OrderedDict
from datetime import datetime
from parsers import *
from resample import *
TRADING = os.path.expanduser("~/trading")
DATA = os.path.expanduser("~/trading/data")
BASE = os.path.expanduser("~/trading/base")
ROOT = os.path.dirname(os.path.abspath(__file__))
CHARTS = os.path.expanduser("~/trading/charts")
app = Flask(__name__)
INSTRUMENTS = json.load(open(os.path.join(BASE_DIR, "instruments.json"), encoding="utf-8"))
PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Мини-терминал</title>
<script src="/static/lightweight-charts.js"></script>
  <link rel="stylesheet" href="/static/style.css">
  <link rel="icon" type="image/x-icon" href="/static/favicon.ico">
<script src="/static/chart.js" defer></script>
<script src="/static/draw.js" defer></script>
<script src="/static/ind.js" defer></script>
<script src="/static/ui.js" defer></script>
</head>
<body>
<h1>МиниТ <span class="lbl">живые графики · бета</span></h1>
<div class="bar">
  <button class="btn tbtn" id="pwrBtn" title="Вкл/выкл подкачку данных">⏻</button>
  <button class="btn tbtn" id="relBtn" title="Перезагрузить страницу" onclick="location.reload()">⟳</button>
  <select id="instSel" class="sel"></select>
  <select id="tfSel" class="sel"></select>
  <select id="barsSel" class="sel">
    <option value="100">100 баров</option>
    <option value="250" selected>250 баров</option>
    <option value="500">500 баров</option>
    <option value="1000">1000 баров</option>
    <option value="0">Вся история</option>
  </select>
  <div class="inddrop">
    <button class="indbtn" id="wlBtn">Инструменты ▾</button>
    <div class="indpanel" id="wlPanel"></div>
  </div>
  <div class="inddrop">
    <button class="indbtn" id="indBtn">Индикаторы ▾</button>
    <div class="indpanel" id="indPanel">
      <label><input type="checkbox" id="ckSMA" checked> <span id="lblSMA">SMA</span></label>
      <label><input type="checkbox" id="ckSMA50"> <span id="lblSMA50">SMA50</span></label>
      <label><input type="checkbox" id="ckEMA"> EMA 20</label>
      <label><input type="checkbox" id="ckBB"> Bollinger (20,2)</label>
      <label><input type="checkbox" id="ckVOL" checked> Объём</label>
      <label><input type="checkbox" id="ckOI"> OI</label>
      <label><input type="checkbox" id="ckRSI"> RSI</label>
      <label><input type="checkbox" id="ckMACD"> MACD</label>
      <label><input type="checkbox" id="ckADX"> ADX</label>
    </div>
  </div>
  <!-- Горизонталь -->
  <button class="btn tbtn" id="btnH" onclick="setMode('h')" title="Горизонталь"><svg width="16" height="16" viewBox="0 0 16 16"><line x1="1" y1="8" x2="15" y2="8" stroke="#cfd3dc" stroke-width="2"/></svg></button>
  <button class="btn tbtn" id="btnS" onclick="setMode('s')" title="Отрезок"><svg width="16" height="16" viewBox="0 0 16 16"><line x1="2" y1="14" x2="14" y2="2" stroke="#cfd3dc" stroke-width="2"/></svg></button>
  <button class="btn tbtn" id="btnV" onclick="setMode('v')" title="Вертикаль"><svg width="16" height="16" viewBox="0 0 16 16"><line x1="8" y1="1" x2="8" y2="15" stroke="#cfd3dc" stroke-width="2"/></svg></button>
  <button class="btn tbtn" onclick="clearAll()" title="Стереть">✕</button>
  <a class="btn tbtn" href="https://yoomoney.ru/to/41001504578880" target="_blank" title="Поддержать проект">💛</a>
  <button class="btn tbtn right" onclick="saveShot()" title="Снимок графика PNG">P</button>
</div>

<div id="props">
  <span>Линия:</span>
  цена 1 <input id="inP1">
  <span id="spP2">цена 2 <input id="inP2"></span>
  <span id="spT1">время 1 <input id="inT1"></span>
  <span id="spT2">время 2 <input id="inT2"></span>
  <button class="btn small" onclick="applyProps()">Применить</button>
  <button class="btn small" onclick="delSel()">Удалить линию</button>
  <button class="btn small" onclick="closeProps()">Отмена</button>
</div>
<div id="live">
  <div id="panMain" class="pan main"><canvas id="ov"></canvas></div>
  <div id="chipBar"><div id="chips"></div><button class="btn btn-mini" id="btnBar" onclick="toggleChips()" title="Свернуть/развернуть полосу">▾</button></div>
  <div id="panRSI" class="pan"><canvas id="ovR"></canvas></div>
  <div id="panMACD" class="pan"><canvas id="ovM"></canvas></div>
  <div id="panADX" class="pan"><canvas id="ovA"></canvas></div>

</div>
<script>
const INSTRUMENTS = {inst_json};
</script>
<div class="foot">
  <span>обратная связь:</span>
  <input id="fbMsg" placeholder="ваше сообщение или предложение">
  <input id="fbTrap" style="display:none" tabindex="-1">
  <input id="fbMail" style="display:none" tabindex="-1">
  <button class="btn" onclick="sendFb()">Отправить</button>
  <span id="fbOk"></span>
  <div class="legal">МиниТ · данные формы используются только для ответа вам</div>
</div>
</body>
</html>
"""


UPD_FLAG = os.path.join(BASE_DIR, "updater", "update_on")


FEEDBACK_FILE = os.path.expanduser("~/trading/feedback.log")
