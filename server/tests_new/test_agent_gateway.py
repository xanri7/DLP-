import tempfile,unittest
from pathlib import Path
from server.database.connection import initialize_database,db
from server.api_routes import create_app
from server.real_world_rules import seed
# Exactly what agent/ produces today: EventReport fields + analyze_event() result
REPORT={"event_id":"a1","channel":"CLIPBOARD","event_type":"COPY","timestamp":"2026-12-06T10:00:00+00:00","content_type":"TEXT","content_length":42,
        "findings_metadata":{"sensitive_types":["AWS_ACCESS_KEY"],"matched_pattern_ids":["AWS_ACCESS_KEY_V1"],"detection_count":1},
        "decision":"ALERT","policy_id":"policy-local","policy_version":"local-v1",
        "matched_rule_id":"local-rule","enforcement_required":False}
class AgentGatewayTests(unittest.TestCase):
 def test_flow(self):
  with tempfile.TemporaryDirectory() as t:
   p=str(Path(t)/"t.db"); initialize_database(p); seed(p); c=create_app(p,"s").test_client()
   c.post("/api/v1/auth/setup",json={"username":"admin","password":"Strong-password-2026"})
   self.assertEqual(c.post("/api/v1/devices/pc1/token",json={}).status_code,401)  # admin only
   c.post("/api/v1/auth/login",json={"username":"admin","password":"Strong-password-2026"})
   real=next(x for x in c.get("/api/v1/policies").get_json()["data"] if x["name"]=="Real-World Protection")
   c.patch("/api/v1/policies/"+real["policy_id"],json={"mode":"ENFORCE"})
   self.assertEqual(c.post("/api/v1/devices/pc1/token",json={}).status_code,404)
   c.post("/api/v1/devices",json={"device_id":"pc1","hostname":"lab-pc","platform":"Windows"})
   tok=c.post("/api/v1/devices/pc1/token",json={}).get_json()["data"]["token"]
   a=c.application.test_client(); H={"Authorization":"Bearer "+tok}  # agent: no cookie
   self.assertEqual(a.post("/api/v1/agent/heartbeat",json={}).status_code,401)
   self.assertEqual(a.post("/api/v1/agent/heartbeat",json={},headers={"Authorization":"Bearer wrong"}).status_code,401)
   v=a.post("/api/v1/agent/heartbeat",json={},headers=H).get_json()["data"]["policy_version"]
   self.assertEqual(c.get("/api/v1/devices").get_json()["data"][0]["status"],"ONLINE")
   r=a.get("/api/v1/agent/policy",headers=H); doc=r.get_json()["data"]
   self.assertEqual(doc["version"],v); self.assertIn("IQ_PHONE",[x["code"] for x in doc["sensitive_types"]])
   self.assertIn("AWS_ACCESS_KEY",[x["sensitive_type"] for b in doc["policies"] for x in b["rules"]])
   self.assertEqual(a.get("/api/v1/agent/policy",headers={**H,"If-None-Match":r.headers["ETag"]}).status_code,304)
   d=a.post("/api/v1/agent/events",json=REPORT,headers=H).get_json()["data"]
   self.assertEqual(d["decision"],"ALERT"); self.assertIsNotNone(d["incident_id"])
   self.assertFalse(d["enforcement_required"]); self.assertEqual(d["policy_version"],"local-v1")
   updated=a.patch("/api/v1/agent/events/a1/enforcement",json={"enforcement_status":"NOT_APPLIED"},headers=H)
   self.assertEqual(updated.status_code,200)
   with db(p) as x: ev=dict(x.execute("SELECT * FROM events WHERE event_id='a1'").fetchone())
   self.assertEqual(ev["enforcement_status"],"NOT_APPLIED")
   self.assertEqual((ev["device_id"],ev["decision"],ev["event_timestamp"]),("pc1","ALERT",REPORT["timestamp"]))
   self.assertIn('"clipboard_char_count": 42',ev["findings_metadata"])
   self.assertIn('"policy_version": "local-v1"',ev["findings_metadata"])
   self.assertEqual(a.post("/api/v1/agent/events",json={**REPORT,"event_id":"a2","content":"secret"},headers=H).status_code,400)  # raw content refused
   self.assertNotIn("/api/v1/agent/events",[l["details"]["path"] for l in c.get("/api/v1/audit-logs").get_json()["data"]])
   c.patch("/api/v1/devices/pc1",json={"status":"DISABLED"})
   self.assertEqual(a.post("/api/v1/agent/heartbeat",json={},headers=H).status_code,403)
   with db(p,True) as x: x.execute("UPDATE devices SET status='ONLINE',last_seen_at='2000-01-01T00:00:00Z'")
   self.assertEqual(c.get("/api/v1/devices").get_json()["data"][0]["status"],"OFFLINE")  # silent device goes offline
if __name__=="__main__": unittest.main()
