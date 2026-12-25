from flask import *
from core import *


@app.route("/")
def index():
    return PAGE.replace("{inst_json}", json.dumps(INSTRUMENTS, ensure_ascii=False))


@app.route("/charts/<name>")
def chart_png(name):
    return send_from_directory(CHARTS, name)


@app.route("/static/<name>")
def static_file(name):
    return send_from_directory(os.path.join(TRADING, "static"), name)
