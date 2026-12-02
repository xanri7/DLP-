"""Phase 6: record an event and open an incident automatically when it is risky."""
from flask import jsonify,request,session
from server.events.event_manager import record_event
from server.events.incident_manager import create_incident
def severity_for(event):
    """BLOCK or sensitive data opens an incident; credit cards raise it one level. None = not risky."""
    meta=event.get("findings_metadata") or {}; types=meta.get("sensitive_types") or []; d=event.get("decision")
    if d!="BLOCK" and not types: return None
    level=(2 if d=="BLOCK" else 1 if d=="ALERT" else 0)+("CREDIT_CARD" in types)
    return ("LOW","MEDIUM","HIGH","CRITICAL")[level]
def record_with_incident(event,db_path=None):
    """Return the new incident_id, or None if the event was a duplicate or not risky."""
    if not record_event(event,db_path): return None
    sev=severity_for(event)
    if not sev: return None
    types=", ".join((event.get("findings_metadata") or {}).get("sensitive_types") or []) or "none"
    return create_incident(f"{event.get('decision') or 'DETECTED'} on {event['channel']}",sev,
        f"Auto-created. Sensitive types: {types}.",event["event_id"],db_path)
def attach_auto_incidents(app,db_path=None):
    @app.post("/api/v1/events")
    def ingest_event():
        if not session.get("admin_id"): return jsonify(error={"code":"unauthorized","message":"Administrator login required"}),401
        b=request.get_json(silent=True) if request.is_json else None
        if not isinstance(b,dict): return jsonify(error={"code":"bad_request","message":"JSON object body required"}),400
        return jsonify(data={"event_id":b.get("event_id"),"incident_id":record_with_incident(b,db_path)}),201
