"""Phase 3: admin REST API (Flask) over the Phase 1 managers. JSON in, {"data"}/{"error"} out."""
from datetime import timedelta
from functools import wraps
from flask import Flask,jsonify,request,session
from server.database.connection import db
from server.users.authentication import create_first_admin,authenticate
from server.policies import policy_manager as pm, rule_manager as rm
from server.policies.policy_engine import evaluate_event
from server.events.event_manager import list_events
from server.events.incident_manager import create_incident,update_incident
from server.devices.device_manager import add_device,list_devices
from server.audit_hooks import attach_audit
from server.safe_regex import attach_regex_guard
from server.auto_incidents import attach_auto_incidents
from server.dashboard import attach_dashboard
from server.password_change import attach_password_change
from server.login_limit import attach_login_limit
from server.secret_key import load_secret_key
from server.search_filters import attach_search
from server.agent_gateway import attach_agent_gateway
def create_app(db_path=None,secret=None):
    app=Flask(__name__); app.config.update(SECRET_KEY=secret or load_secret_key(db_path),
        SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Strict",
        PERMANENT_SESSION_LIFETIME=timedelta(days=30))
    ok=lambda d,code=200: (jsonify(data=d),code)
    err=lambda code,msg,status: (jsonify(error={"code":code,"message":msg}),status)
    body=lambda: request.get_json(silent=True) if request.is_json else None  # JSON only: blocks form-based CSRF
    def admin(f):
        @wraps(f)
        def w(*a,**k):
            if not session.get("admin_id"): return err("unauthorized","Administrator login required",401)
            if request.method!="GET" and not isinstance(body(),dict): return err("bad_request","JSON object body required",400)
            try: return f(*a,**k)
            except TypeError: return err("validation_error","Unknown or missing fields",400)  # bad **body() keys
        return w
    @app.errorhandler(ValueError)
    def bad(e):
        nf="not found" in str(e).lower(); return err("not_found" if nf else "validation_error",str(e),404 if nf else 400)
    @app.get("/api/v1/auth/setup-status")
    def setup_status():
        with db(db_path) as c:
            configured = c.execute("SELECT EXISTS(SELECT 1 FROM administrators)").fetchone()[0]
        return ok({"setup_required": not bool(configured)})
    @app.post("/api/v1/auth/setup")
    def setup():
        b=body() or {}; return ok({"admin_id":create_first_admin(b.get("username"),b.get("password"),db_path)},201)
    @app.post("/api/v1/auth/login")
    def login():
        b=body() or {}; who=authenticate(b.get("username"),b.get("password"),db_path)
        if not who: return err("unauthorized","Invalid username or password",401)
        session.clear(); session.update(who); session.permanent=True; return ok(who)
    @app.get("/api/v1/auth/session")
    @admin
    def session_status(): return ok({"admin_id":session["admin_id"],"username":session.get("username")})
    @app.post("/api/v1/auth/logout")
    def logout(): session.clear(); return "",204
    @app.get("/api/v1/policies")
    @admin
    def policies(): return ok(pm.get_policies(db_path))
    @app.post("/api/v1/policies")
    @admin
    def new_policy(): return ok(pm.get_policy(pm.create_policy(db_path=db_path,**body()),db_path),201)
    @app.get("/api/v1/policies/<pid>")
    @admin
    def policy(pid):
        p=pm.get_policy(pid,db_path); return ok(p) if p else err("not_found","Policy not found",404)
    @app.patch("/api/v1/policies/<pid>")
    @admin
    def edit_policy(pid):
        b=body(); p=pm.set_policy_enabled(pid,b.pop("enabled"),db_path) if "enabled" in b else None
        return ok(pm.update_policy(pid,db_path,**b) if b else p)
    @app.delete("/api/v1/policies/<pid>")
    @admin
    def del_policy(pid): pm.delete_policy(pid,db_path); return "",204
    @app.post("/api/v1/policies/<pid>/evaluate")
    @admin
    def evaluate(pid): return ok(evaluate_event(pid,body(),db_path))
    @app.get("/api/v1/policies/<pid>/rules")
    @admin
    def rules(pid): return ok(rm.list_rules(pid,db_path))
    @app.post("/api/v1/policies/<pid>/rules")
    @admin
    def new_rule(pid): return ok({"rule_id":rm.create_rule(pid,db_path=db_path,**body())},201)
    @app.patch("/api/v1/rules/<rid>")
    @admin
    def edit_rule(rid): rm.update_rule(rid,db_path,**body()); return ok({"rule_id":rid})
    @app.delete("/api/v1/rules/<rid>")
    @admin
    def del_rule(rid): rm.delete_rule(rid,db_path); return "",204
    @app.get("/api/v1/sensitive-types")
    @admin
    def types(): return ok(rm.list_sensitive_types(db_path))
    @app.post("/api/v1/sensitive-types")
    @admin
    def new_type(): return ok({"sensitive_type_id":rm.create_sensitive_type(db_path=db_path,**body())},201)
    @app.get("/api/v1/events")
    @admin
    def events(): return ok(list_events(request.args.get("limit",100,type=int),db_path))
    @app.get("/api/v1/incidents")
    @admin
    def incidents():
        with db(db_path) as c: rows=c.execute("SELECT * FROM incidents ORDER BY created_at DESC LIMIT 500").fetchall()
        return ok([dict(r) for r in rows])
    @app.post("/api/v1/incidents")
    @admin
    def new_incident(): return ok({"incident_id":create_incident(db_path=db_path,**body())},201)
    @app.patch("/api/v1/incidents/<iid>")
    @admin
    def edit_incident(iid): update_incident(iid,db_path=db_path,**body()); return ok({"incident_id":iid})
    @app.get("/api/v1/devices")
    @admin
    def devices(): return ok(list_devices(db_path))
    @app.post("/api/v1/devices")
    @admin
    def new_device(): return ok({"device_id":add_device(db_path=db_path,**body())},201)
    attach_audit(app,db_path); attach_regex_guard(app); attach_auto_incidents(app,db_path); attach_dashboard(app); attach_password_change(app,db_path); attach_login_limit(app,db_path); attach_search(app,db_path); attach_agent_gateway(app,db_path)
    return app
if __name__=="__main__":
    # Keep the legacy module entry point consistent with the unified Server startup.
    from run import start_server
    start_server()
