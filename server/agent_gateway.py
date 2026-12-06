"""Phase 13: server side of the Agent link. The admin issues a token per device; the Agent sends it as
'Authorization: Bearer <token>' to /api/v1/agent/heartbeat, /policy and /events. Raw content is refused."""
import hashlib,json,secrets
from flask import jsonify,request,session
from server.database.connection import db
from server.policies.policy_manager import get_policies,get_policy_bundle
from server.policies.policy_engine import evaluate_event
from server.policies.rule_manager import list_sensitive_types
from server.auto_incidents import record_with_incident
DDL="""CREATE TABLE IF NOT EXISTS device_tokens(device_id TEXT PRIMARY KEY REFERENCES devices(device_id) ON DELETE CASCADE,
token_hash TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')))"""
NOW="strftime('%Y-%m-%dT%H:%M:%fZ','now')"
RANK={"NO_MATCH":0,"ALLOW":1,"ALERT":2,"BLOCK":3}
META=("file_extension","file_size","source_type","destination_type","sensitive_types","detection_count","matched_pattern_ids",
      "application","process_name","file_count","classification","source_pattern_id")
err=lambda code,msg,status: (jsonify(error={"code":code,"message":msg}),status)
sha=lambda s: hashlib.sha256(s.encode()).hexdigest()
def policy_doc(db_path=None):
    """What the Agent needs to decide offline: enabled policies with their rules, and the type patterns. version changes when any of it does."""
    types=list_sensitive_types(db_path); code={t["sensitive_type_id"]:t["code"] for t in types}
    pols=[b for b in (get_policy_bundle(p["policy_id"],db_path) for p in get_policies(db_path) if p["enabled"]) if b]
    for b in pols:
        for r in b["rules"]: r["sensitive_type"]=code.get(r["sensitive_type_id"])
    doc={"policies":pols,"sensitive_types":[{k:t[k] for k in ("code","name","pattern")} for t in types if t["enabled"]]}
    doc["version"]=sha(json.dumps(doc,sort_keys=True))[:16]; return doc
def decide(event,db_path=None):
    """The strictest decision over all enabled policies (BLOCK > ALERT > ALLOW)."""
    best={"decision":"NO_MATCH","policy_id":None,"enforcement_required":False}
    for p in get_policies(db_path):
        if not p["enabled"]: continue
        r=evaluate_event(p["policy_id"],event,db_path)
        if (RANK[r["decision"]],r["enforcement_required"])>(RANK[best["decision"]],best["enforcement_required"]):
            best={"decision":r["decision"],"policy_id":p["policy_id"],"enforcement_required":r["enforcement_required"]}
    return best
def to_event(b,device_id):
    """Map the Agent's report (common/contracts.py EventReport + detection result) to the server's event shape."""
    if "content" in b: raise ValueError("Raw content must never be sent to the server")
    nested=b.get("findings_metadata") or {}
    if not isinstance(nested,dict): raise ValueError("findings_metadata must be an object")
    meta={**{k:b[k] for k in META if k in b},**nested}
    if b.get("content_length") is not None: meta["clipboard_char_count" if b.get("channel")=="CLIPBOARD" else "file_size"]=b["content_length"]
    if b.get("content_type"): meta["mime_type"]=b["content_type"]
    return {"event_id":b.get("event_id"),"device_id":device_id,"channel":b.get("channel"),"event_type":b.get("event_type"),
            "event_timestamp":b.get("event_timestamp") or b.get("timestamp"),"findings_metadata":meta,
            "enforcement_status":b.get("enforcement_status","NOT_APPLIED")}
def attach_agent_gateway(app,db_path=None):
    def device():
        """Device id for a valid Bearer token, also marking it ONLINE. None = no or bad token, False = disabled."""
        tok=request.headers.get("Authorization","").removeprefix("Bearer ").strip()
        if not tok: return None
        with db(db_path,True) as c:
            c.execute(DDL); r=c.execute("SELECT d.device_id,d.status FROM device_tokens t JOIN devices d USING(device_id) WHERE t.token_hash=?",(sha(tok),)).fetchone()
            if not r: return None
            if r["status"]=="DISABLED": return False
            c.execute(f"UPDATE devices SET status='ONLINE',last_seen_at={NOW} WHERE device_id=?",(r["device_id"],))
        return r["device_id"]
    def agent(f):
        from functools import wraps
        @wraps(f)
        def w(*args,**kwargs):
            did=device()
            if did is None: return err("unauthorized","Valid device token required",401)
            if did is False: return err("forbidden","Device is disabled",403)
            return f(did,*args,**kwargs)
        return w
    def admin_json():
        if not session.get("admin_id"): return err("unauthorized","Administrator login required",401)
        if not isinstance(request.get_json(silent=True) if request.is_json else None,dict): return err("bad_request","JSON object body required",400)
    @app.post("/api/v1/devices/<did>/token")
    def issue_token(did):
        """New token for the device; replaces any old one. Shown once, only its hash is stored."""
        if (e:=admin_json()): return e
        tok=secrets.token_urlsafe(32)
        with db(db_path,True) as c:
            c.execute(DDL)
            if not c.execute("SELECT 1 FROM devices WHERE device_id=?",(did,)).fetchone(): raise ValueError("Device not found")
            c.execute("INSERT INTO device_tokens(device_id,token_hash) VALUES(?,?) ON CONFLICT(device_id) DO UPDATE SET token_hash=excluded.token_hash,created_at=excluded.created_at",(did,sha(tok)))
        return jsonify(data={"device_id":did,"token":tok}),201
    @app.patch("/api/v1/devices/<did>")
    def set_device_status(did):
        if (e:=admin_json()): return e
        s=request.get_json().get("status")
        if s not in ("PENDING","ONLINE","OFFLINE","DISABLED"): raise ValueError("Invalid status")
        with db(db_path,True) as c:
            if not c.execute("UPDATE devices SET status=? WHERE device_id=?",(s,did)).rowcount: raise ValueError("Device not found")
        return jsonify(data={"device_id":did,"status":s})
    @app.before_request
    def mark_offline():  # a device that stopped calling for 5 minutes shows as OFFLINE
        if request.method=="GET" and request.path=="/api/v1/devices":
            with db(db_path,True) as c: c.execute(f"UPDATE devices SET status='OFFLINE' WHERE status='ONLINE' AND last_seen_at<strftime('%Y-%m-%dT%H:%M:%fZ','now','-5 minutes')")
    @app.post("/api/v1/agent/heartbeat")
    @agent
    def heartbeat(did): return jsonify(data={"device_id":did,"policy_version":policy_doc(db_path)["version"]})
    @app.get("/api/v1/agent/policy")
    @agent
    def agent_policy(did):
        doc=policy_doc(db_path); r=jsonify(data=doc); r.set_etag(doc["version"])
        return r.make_conditional(request)  # 304 when If-None-Match has the current version
    @app.post("/api/v1/agent/events")
    @agent
    def agent_event(did):
        b=request.get_json(silent=True) if request.is_json else None
        if not isinstance(b,dict): return err("bad_request","JSON object body required",400)
        decision=b.get("decision")
        if decision not in ("ALLOW","BLOCK","ALERT","NO_MATCH"):
            return err("bad_request","Agent decision is required and must be valid",400)
        if type(b.get("enforcement_required",False)) is not bool:
            return err("bad_request","enforcement_required must be boolean",400)
        ev=to_event(b,did)
        ev.update(decision=decision,policy_id=b.get("policy_id"))
        ev["findings_metadata"]["policy_version"]=b.get("policy_version")
        ev["findings_metadata"]["matched_rule_id"]=b.get("matched_rule_id")
        incident_id=record_with_incident(ev,db_path)
        return jsonify(data={"event_id":ev["event_id"],"decision":decision,
            "policy_id":ev["policy_id"],"policy_version":b.get("policy_version"),
            "enforcement_required":b.get("enforcement_required",False),
            "incident_id":incident_id}),201

    @app.patch("/api/v1/agent/events/<eid>/enforcement")
    @agent
    def agent_enforcement(did,eid):
        b=request.get_json(silent=True) if request.is_json else None
        if not isinstance(b,dict) or set(b)!={"enforcement_status"}:
            return err("bad_request","enforcement_status is required",400)
        status=b["enforcement_status"]
        if status not in ("NOT_APPLIED","APPLIED","FAILED","UNKNOWN"):
            return err("bad_request","Invalid enforcement_status",400)
        with db(db_path,True) as c:
            cur=c.execute("UPDATE events SET enforcement_status=? WHERE event_id=? AND device_id=?",
                          (status,eid,did))
            if cur.rowcount!=1:
                return err("not_found","Agent event not found",404)
        return jsonify(data={"event_id":eid,"enforcement_status":status})
