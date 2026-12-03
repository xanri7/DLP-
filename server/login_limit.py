"""Phase 9: lock login for an (IP, username) pair after too many failed attempts."""
import threading,time
from flask import jsonify,request
# shortcut: counters live in memory, so they reset on restart and are per process; move to the DB if the server runs multiple workers
def attach_login_limit(app,max_fails=5,window=900,clock=time.monotonic):
    fails,lock={},threading.Lock()
    key=lambda: (request.remote_addr,str((request.get_json(silent=True) or {}).get("username","")).strip().casefold())
    is_login=lambda: request.method=="POST" and request.path.endswith("/auth/login")
    @app.before_request
    def check():
        if not is_login(): return
        k,now=key(),clock()
        with lock: hits=fails[k]=[t for t in fails.get(k,[]) if now-t<window]
        if len(hits)>=max_fails:
            wait=int(window-(now-hits[0]))+1
            r=jsonify(error={"code":"too_many_attempts","message":f"Too many failed logins. Try again in {wait//60+1} minutes."})
            r.status_code=429; r.headers["Retry-After"]=str(wait); return r
    @app.after_request
    def count(resp):
        if is_login() and resp.status_code in (200,401):
            with lock:
                if resp.status_code==401: fails.setdefault(key(),[]).append(clock())
                else: fails.pop(key(),None)
        return resp
