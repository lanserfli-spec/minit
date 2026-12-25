#!/bin/bash
# set_anchor.sh — якорь профиля объёма
# ./set_anchor.sh fut|ofz "ГГГГ-ММ-ДД ЧЧ:ММ"
python3 - "$1" "$2" <<'PY'
import sys, json, os, datetime
key, dt = sys.argv[1], sys.argv[2]
if key not in ("fut", "ofz") or not dt:
    print('Использование: ./set_anchor.sh fut|ofz "ГГГГ-ММ-ДД ЧЧ:ММ"'); sys.exit(1)
try:
    datetime.datetime.strptime(dt, "%Y-%m-%d %H:%M")
except ValueError:
    print('Ошибка: нужен формат "ГГГГ-ММ-ДД ЧЧ:ММ", например "2025-06-10 10:00"'); sys.exit(1)
B = "/home/padomir/trading/base"
ap = os.path.join(B, "anchors.json")
txtp = os.path.join(B, "anchor_day.txt" if key == "fut" else "anchor_1h.txt")
data = {}
if os.path.exists(ap):
    try:
        data = json.load(open(ap, encoding="utf-8"))
    except Exception:
        data = {}
data[key] = dt
json.dump(data, open(ap, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
open(txtp, "w").write(dt + "\n")
if json.load(open(ap, encoding="utf-8")).get(key) != dt or open(txtp).read().strip() != dt:
    print("ОШИБКА: якорь не сохранился."); sys.exit(1)
when = datetime.datetime.strptime(dt, "%Y-%m-%d %H:%M").strftime("%d.%m.%Y %H:%M")
name = "Фьючерс (дневки)" if key == "fut" else "ОФЗ 26238 (часовик и минутки)"
files = ["rgbif_daily.csv"] if key == "fut" else ["ofz26238_1h.csv", "ofz26238_1min.csv"]
print("=== Итог ===")
print(f"{name}: якорь профиля объёма переставлен на {when} — проверено в настройках.")
for f in files:
    try:
        last = open(os.path.join(B, f), encoding="utf-8").readlines()[-1].split(",")[0]
    except Exception:
        last = "файл не найден"
    print(f"База котировок ({f}): последний бар {last}.")
print("Готово: настройки якоря обновлены.")
PY
