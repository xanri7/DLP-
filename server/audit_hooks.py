"""Phase 4: record every admin write (and failed logins) in audit_logs. Request bodies are never logged."""
import json
from flask import g,jsonify,request,session
from server.audit.audit_manager import record_audit
from server.database.connection import db
def attach_audit(app,db_path=None):
    @app.before_request
    def who(): g.admin_id=session.get("admin_id")  # logout/password change clear the session before after_request
    @app.after_request
    def audit(resp):
        failed_login=request.path.endswith("/auth/login") and resp.status_code==401
        agent=request.path.startswith("/api/v1/agent/")  # device traffic is already in events, not admin actions
        if request.method in ("POST","PATCH","DELETE") and not agent and (resp.status_code<400 or failed_login):
            parts=request.path.split("/")  # /api/v1/<resource>/<id>/...
            data=(resp.get_json(silent=True) or {}).get("data") if resp.is_json else None
            tid=parts[4] if len(parts)>4 else next((v for k,v in (data or {}).items() if k.endswith("_id")),None) if isinstance(data,dict) else None
            details={"path":request.path,"status":resp.status_code}
            if failed_login: details["username"]=str((request.get_json(silent=True) or {}).get("username",""))[:80]
            try: record_audit("LOGIN_FAILED" if failed_login else f"{request.method} {request.endpoint}",parts[3],tid,session.get("admin_id") or g.get("admin_id"),details,db_path)
            except Exception: app.logger.exception("Audit write failed")  # action already committed; don't turn it into a 500
        return resp
    @app.get("/api/v1/audit-logs")
    def audit_logs():
        if not session.get("admin_id"): return jsonify(error={"code":"unauthorized","message":"Administrator login required"}),401
        with db(db_path) as c: rows=[dict(r) for r in c.execute("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 500")]
        for r in rows: r["details"]=json.loads(r["details"])
        return jsonify(data=rows)
