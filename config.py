# Настройки программы. Переносится вместе со скриптом без правок.
CONFIG = {
    "charts_dir": "charts",          # куда складывать графики (относительно скрипта)
    "instruments": {
        "ofz26238": {
            "name": "ОФЗ 26238",
            "secid": "SU26238RMFS4",
            "timeframes": {
                "1d": {"window": 30},
                "1h": {"window": 170, "anchor": "2026-12-16 02:00"},
                "1m": {},
            },
        },
        "rgbif": {
            "name": "RGBIF",
            "secid": "RGBIF",        # проверьте тикер в своих запросах к API
            "timeframes": {
                "1d": {"window": 30},
            },
        },
    },
    "indicators": {
        "rsi": {"period": 14},
        "macd": {"fast": 12, "slow": 26, "signal": 9},
    },
}
