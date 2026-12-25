#!/usr/bin/env bash
# Удаление инструмента через диалоговые окна
DIR=/home/padomir/trading
cd "$DIR" || exit 1
CODES=$(python3 -c "import json; ks=[k for k in json.load(open('instruments.json')) if k not in ('rgbif','ofz26238')]; print('\n'.join(ks))")
[ -n "$CODES" ] || { zenity --info --title="Пусто" --text="Пользовательских инструментов нет — удалять нечего."; exit 1; }
CODE=$(echo "$CODES" | zenity --list --title="Удаление инструмента" \
  --text="Выберите инструмент:" --column="Код" --hide-header) || exit 1
NAME=$(python3 -c "import json; print(json.load(open('instruments.json'))['$CODE'].get('name','$CODE'))")
zenity --question --title="Подтверждение" \
  --text="Удалить «$NAME» ($CODE)?\nФайл данных тоже будет стёрт." || exit 1
cp instruments.json instruments.json.bak
python3 - "$CODE" <<'PYEOF' || { zenity --error --text="Ошибка удаления"; exit 1; }
import json, sys, os
code = sys.argv[1]
cfg = json.load(open("instruments.json"))
entry = cfg.pop(code, {})
json.dump(cfg, open("instruments.json", "w"), ensure_ascii=False, indent=2)
path = entry.get("folder", "")
if path and os.path.exists(path):
    os.remove(path)
PYEOF
pkill -f 'webapp.py'; sleep 2
nohup /usr/bin/python3 "$DIR/webapp.py" >> "$DIR/webapp.log" 2>&1 &
zenity --info --title="Готово" --text="Инструмент «$NAME» ($CODE) удалён.\nОбновите страницу (Ctrl+R)"
