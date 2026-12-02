"""Phase 7: serve the single-page admin dashboard (server/dashboard_ui/index.html) at /."""
from pathlib import Path
from flask import send_file
PAGE=Path(__file__).parent/"dashboard_ui"/"index.html"
def attach_dashboard(app):
    @app.get("/")
    def dashboard():
        r=send_file(PAGE,max_age=0)
        r.headers.update({"Content-Security-Policy":"default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'",
                          "X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer"})
        return r
