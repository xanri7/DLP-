"""Phase 8: let the logged-in admin change their password (current password required)."""
import os
from flask import jsonify,request,session
from server.database.connection import db
from server.users.authentication import authenticate,_hash
def change_password(admin_id,username,current,new,db_path=None):
    if not authenticate(username,current,db_path): raise PermissionError("Current password is wrong")
    if current==new: raise ValueError("New password must be different")
    if not isinstance(new,str) or len(new)<12: raise ValueError("New password must be at least 12 characters")
    salt=os.urandom(16); digest=_hash(new,salt)
    with db(db_path,True) as c: c.execute("UPDATE administrators SET password_hash=?,password_salt=? WHERE admin_id=?",(digest,salt.hex(),admin_id))
def attach_password_change(app,db_path=None):
    @app.post("/api/v1/auth/password")
    def password():
        if not session.get("admin_id"): return jsonify(error={"code":"unauthorized","message":"Administrator login required"}),401
        b=request.get_json(silent=True) if request.is_json else None
        if not isinstance(b,dict): return jsonify(error={"code":"bad_request","message":"JSON object body required"}),400
        try: change_password(session["admin_id"],session["username"],b.get("current_password"),b.get("new_password"),db_path)
        except PermissionError as e: return jsonify(error={"code":"wrong_password","message":str(e)}),403
        session.clear(); return "",204  # force a fresh login with the new password
