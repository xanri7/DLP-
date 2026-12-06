"""Phase 9: lock login for an (IP, username) pair after too many failed attempts. Kept in the DB so a restart keeps the lock."""
import time
from flask import jsonify,request
from server.database.connection import db
DDL="CREATE TABLE IF NOT EXISTS login_failures(k TEXT NOT NULL, at REAL NOT NULL)"  # created on first login, not at import
def attach_login_limit(app,db_path=None,max_fails=5,window=900,clock=time.time):
    key=lambda: f"{request.remote_addr}|{str((request.get_json(silent=True) or {}).get('username','')).strip().casefold()}"
    is_login=lambda: request.method=="POST" and request.path.endswith("/auth/login")
    @app.before_request
    def check():
        if not is_login(): return
        k,now=key(),clock()
        with db(db_path,True) as c:
            c.execute(DDL); c.execute("DELETE FROM login_failures WHERE at<=?",(now-window,))
            hits=[r[0] for r in c.execute("SELECT at FROM login_failures WHERE k=? ORDER BY at",(k,))]
        if len(hits)>=max_fails:
            wait=max(1,int(window-(now-hits[0])))
            minutes=max(1,(wait+59)//60)
            r=jsonify(error={"code":"too_many_attempts","message":f"Too many failed logins. Try again in {minutes} minutes."})
            r.status_code=429; r.headers["Retry-After"]=str(wait); return r
    @app.after_request
    def count(resp):
        if is_login() and resp.status_code in (200,401):
            with db(db_path,True) as c:
                c.execute(DDL)
                if resp.status_code==401: c.execute("INSERT INTO login_failures VALUES(?,?)",(key(),clock()))
                else: c.execute("DELETE FROM login_failures WHERE k=?",(key(),))
        return resp
