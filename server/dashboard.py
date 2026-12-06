"""Phase 7/14: serve the admin control panel (server/control_panel: index.html, app.js, style.css) at /."""
from pathlib import Path
from flask import abort,send_from_directory
DIR=Path(__file__).parent/"control_panel"
CSP="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
def attach_dashboard(app):
    def send(name):
        r=send_from_directory(DIR,name,max_age=0)
        r.headers.update({"Content-Security-Policy":CSP,"X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer"})
        return r
    @app.get("/")
    def dashboard(): return send("index.html")
    @app.get("/assets/<name>")
    def assets(name): return send(name) if name in ("app.js","style.css") else abort(404)
