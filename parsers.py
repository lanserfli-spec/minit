import calendar, csv, glob, json, os, subprocess
from collections import OrderedDict
from datetime import datetime


def read_text(path):
    try:
        return open(path, encoding="utf-8").read()
    except UnicodeDecodeError:
        return open(path, encoding="cp1251").read()

def to_int(s):
    s = (s or "").replace(" ", "").replace("\xa0", "").strip()
    try:
        return int(float(s))
    except ValueError:
        return 0

def to_float(s):
    s = (s or "").replace(" ", "").replace("\xa0", "").replace(",", ".").strip()
    try:
        return float(s)
    except ValueError:
        return 0.0


class Parser:
    """Общая основа: контракт parse(path) -> список баров (dict с ключами t,d,o,h,l,c,v,oi)."""

    def parse(self, path):
        raise NotImplementedError


class MoexCsvParser(Parser):
    """CSV с шапкой BOARDID/TRADEDATE (выгрузка MOEX), дата ДД.ММ.ГГГГ."""

    def parse(self, path):
        lines = read_text(path).splitlines()
        idx = next((i for i, l in enumerate(lines)
                    if l.startswith("BOARDID") or l.startswith("TRADEDATE")), None)
        if idx is None:
            return []
        rows = []
        for r in csv.DictReader(lines[idx:]):
            if not (r.get("OPEN") or r.get("HIGH") or r.get("LOW") or r.get("CLOSE")):
                continue
            t = datetime.strptime(r["TRADEDATE"].strip(), "%d.%m.%Y")
            rows.append({"t": calendar.timegm(t.timetuple()), "d": t.strftime("%Y-%m-%d"),
                         "o": to_float(r.get("OPEN")), "h": to_float(r.get("HIGH")),
                         "l": to_float(r.get("LOW")), "c": to_float(r.get("CLOSE")),
                         "v": to_int(r.get("VOLUME")), "oi": to_int(r.get("OPENPOSITION"))})
        return rows


class FinamTxtParser(Parser):
    """Тики/минутки Финама с разделителем ';' и шапкой <TICKER>."""

    def parse(self, path):
        rows = []
        for line in read_text(path).splitlines():
            p = [x.strip() for x in line.split(";")]
            if len(p) < 9 or p[0].startswith("<"):
                continue
            try:
                t = datetime.strptime(p[2] + p[3], "%Y%m%d%H%M%S")
                o, h, l, c = float(p[4]), float(p[5]), float(p[6]), float(p[7])
            except ValueError:
                continue
            rows.append({"t": calendar.timegm(t.timetuple()), "d": "",
                         "o": o, "h": h, "l": l, "c": c,
                         "v": to_int(p[8]), "oi": to_int(p[9]) if len(p) > 9 else 0})
        return rows


class CsvDtParser(Parser):
    """CSV «YYYY-MM-DD HH:MM:SS,o,h,l,c,v» без шапки."""

    def parse(self, path):
        rows = []
        for line in read_text(path).splitlines()[1:]:
            p = line.strip().split(",")
            if len(p) < 6:
                continue
            try:
                t = datetime.strptime(p[0], "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            rows.append({"t": calendar.timegm(t.timetuple()), "d": "",
                         "o": to_float(p[1]), "h": to_float(p[2]),
                         "l": to_float(p[3]), "c": to_float(p[4]),
                         "v": to_int(p[5]), "oi": 0})
        return rows


class SimpleCsvParser(Parser):
    """Формат date,open,high,low,close,vol,oi,dt, дата ДД.ММ.ГГГГ."""

    def parse(self, path):
        from datetime import timezone
        rows = []
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                parts = [p.strip() for p in line.strip().split(",")]
                if len(parts) < 5 or not parts[0] or parts[0][0].isalpha():
                    continue  # шапка, пустые и служебные строки
                try:
                    s = parts[0]
                    try:
                        dt = datetime.strptime(s, "%d.%m.%Y %H:%M")
                    except ValueError:
                        dt = datetime.strptime(s, "%d.%m.%Y")
                    t = int(dt.replace(tzinfo=timezone.utc).timestamp())
                    rows.append({
                        "t": t,
                        "o": float(parts[1]), "h": float(parts[2]),
                        "l": float(parts[3]), "c": float(parts[4]),
                        "v": float(parts[5]) if len(parts) > 5 and parts[5] else 0.0,
                        "oi": float(parts[6]) if len(parts) > 6 and parts[6] else 0.0,
                    })
                except (ValueError, IndexError):
                    continue
        return rows


PARSERS = {
    "moex_csv": MoexCsvParser,
    "finam_txt": FinamTxtParser,
    "csv_dt": CsvDtParser,
    "simple_csv": SimpleCsvParser,
}

def get_parser(kind):
    """Фабрика: парсер по полю kind из instruments.json."""
    cls = PARSERS.get(kind)
    if cls is None:
        raise ValueError("неизвестный kind парсера: %r" % kind)
    return cls()


def newest(folder, pattern):
    from core import DATA  # поздний импорт: core сам подключает parsers, прямой нельзя
    files = sorted(glob.glob(os.path.join(DATA, folder, pattern)), key=os.path.getmtime)
    return files[-1] if files else None
