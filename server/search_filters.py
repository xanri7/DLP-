"""Phase 11: filter and search events/incidents. GET /api/v1/search/events|incidents?field=..&q=..&from=YYYY-MM-DD&to=YYYY-MM-DD"""
import json
from datetime import date,timedelta
from flask import jsonify,request,session
from server.database.connection import db
ENUMS={"decision":("ALLOW","BLOCK","ALERT","NO_MATCH"),"severity":("LOW","MEDIUM","HIGH","CRITICAL"),"status":("OPEN","INVESTIGATING","RESOLVED","CLOSED")}
SPEC={"events":("received_at","event_id||' '||event_type",("channel","decision","device_id")),  # (time column, text searched by q, exact filters)
      "incidents":("created_at","title||' '||description",("severity","status","event_id"))}
def search(kind,args,db_path=None):
    tcol,qcol,fields=SPEC[kind]; where,vals=[],[]
    for f in fields:
        v=args.get(f)
        if not v: continue
        if f in ENUMS and v not in ENUMS[f]: raise ValueError(f"Invalid {f}")
        where.append(f"{f}=?"); vals.append(v)
    if args.get("q"): where.append(f"instr(lower({qcol}),lower(?))>0"); vals.append(args["q"][:100])
    if kind=="events" and args.get("type"):  # sensitive type inside findings_metadata JSON
        where.append("EXISTS(SELECT 1 FROM json_each(findings_metadata,'$.sensitive_types') WHERE value=?)"); vals.append(args["type"])
    for k,op,extra in (("from",">=",0),("to","<",1)):  # "to" includes the whole day
        if not args.get(k): continue
        try: day=date.fromisoformat(args[k])
        except ValueError: raise ValueError(f"{k} must be YYYY-MM-DD") from None
        where.append(f"{tcol}{op}?"); vals.append((day+timedelta(days=extra)).isoformat())
    sql=f"SELECT * FROM {kind}"+(" WHERE "+" AND ".join(where) if where else "")+f" ORDER BY {tcol} DESC LIMIT 500"
    with db(db_path) as c: rows=[dict(r) for r in c.execute(sql,vals)]
    if kind=="events":
        for r in rows: r["findings_metadata"]=json.loads(r["findings_metadata"])
    return rows
def attach_search(app,db_path=None):
    @app.get("/api/v1/search/<kind>")
    def search_route(kind):
        if not session.get("admin_id"): return jsonify(error={"code":"unauthorized","message":"Administrator login required"}),401
        if kind not in SPEC: return jsonify(error={"code":"not_found","message":"Unknown search"}),404
        return jsonify(data=search(kind,request.args,db_path))
