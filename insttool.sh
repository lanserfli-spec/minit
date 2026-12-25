#!/usr/bin/env bash
# Установка инструмента в терминал через диалоговые окна
DIR=/home/padomir/trading
cd "$DIR" || { zenity --error --text="Нет папки $DIR"; exit 1; }
cp instruments.json instruments.json.bak

FILE=$(zenity --file-selection --title="Выберите выгрузку из Финама (CSV или TXT)" \
  --filename="$HOME/Загрузки/" --file-filter='Выгрузки Финам | *.csv *.txt') || exit 1

NAME=$(zenity --entry --title="Шаг 1 из 3: название" \
  --text="Как показать инструмент в списке?" --entry-text="Сбер") || exit 1
CODE=$(zenity --entry --title="Шаг 2 из 3: код" \
  --text="Строчные латинские буквы, цифры, подчёркивание (придумайте, например sber)" \
  --entry-text="") || exit 1
echo "$CODE" | grep -Eq '^[a-z][a-z0-9_]{0,20}$' || {
  zenity --error --title="Код не подходит" \
  --text="«$CODE»: нужны строчные латинские буквы, цифры, подчёркивание"; exit 1; }

PER=$(zenity --list --radiolist --title="Шаг 3 из 3: периодичность" \
  --column=" " --column="Тип данных" \
  TRUE "1 день (дневной график)" FALSE "Минутки (собрать из тиков)") || exit 1
case "$PER" in *"день"*) TF=D;; *) TF=1;; esac
OUT="base/${CODE}_daily.csv"
[ "$TF" = "D" ] || OUT="base/${CODE}_1min.csv"

python3 finam2term.py "$FILE" "$OUT" || { zenity --error --text="Конвертация не удалась — проверьте файл выгрузки"; exit 1; }
[ -s "$OUT" ] || { zenity --error --text="Конвертер не записал баров: в выгрузке нет данных?"; exit 1; }

# шапка CSV, как у rgbif_daily.csv
python3 - "$OUT" <<'PYEOF' || { zenity --error --text="Ошибка добавления шапки"; exit 1; }
import sys
p = sys.argv[1]
lines = open(p).read().splitlines()
if not (lines and lines[0].startswith("date,open")):
    open(p, "w").write("date,open,high,low,close,vol,oi,dt\n" + "\n".join(lines) + "\n")
PYEOF

python3 - "$CODE" "$NAME" "$OUT" "$TF" <<'PYEOF' || { zenity --error --text="Ошибка записи конфига"; exit 1; }
import json, sys, copy
code, name, path, tf = sys.argv[1:5]
cfg = json.load(open("instruments.json"))
if code in cfg:
    sys.exit(f"инструмент {code} уже есть — сначала удалите его")
entry = copy.deepcopy(cfg.get("rgbif", {}))
entry["name"] = name
entry["folder"] = path
entry["label"] = code.upper()
entry["kind"] = "moex_csv"
entry["timeframes"] = [["D", "день"]] if tf == "D" else [["1", "минутка"]]
cfg[code] = entry
json.dump(cfg, open("instruments.json", "w"), ensure_ascii=False, indent=2)
PYEOF

pkill -f 'webapp.py'; sleep 2
nohup /usr/bin/python3 "$DIR/webapp.py" >> "$DIR/webapp.log" 2>&1 &
sleep 3
if curl -s "http://127.0.0.1:5000/api/quotes?inst=${CODE}&tf=${TF}" | grep -q '"c"'; then
  zenity --info --title="Готово" --text="Инструмент «$NAME» ($CODE) установлен.\nОбновите страницу (Ctrl+R)"
else
  zenity --warning --title="Проверьте" \
  --text="Инструмент записан, но сервер не отдал данные.\nСмотрите $DIR/webapp.log"
fi
