import tempfile,unittest
from pathlib import Path
from server.database.connection import initialize_database
from server.api_routes import create_app
from unittest import mock
from server.auto_incidents import severity_for,record_with_incident
ev=lambda eid,d=None,types=(): {"event_id":eid,"channel":"CLIPBOARD","event_type":"COPY","event_timestamp":"2026-12-02T00:00:00Z","decision":d,"findings_metadata":{"sensitive_types":list(types)}}
class AutoIncidentTests(unittest.TestCase):
 def test_severity(self):
  for d,t,s in [(None,(),None),("ALLOW",(),None),(None,["EMAIL_ADDRESS"],"LOW"),("ALERT",["EMAIL_ADDRESS"],"MEDIUM"),
                ("ALERT",["CREDIT_CARD"],"HIGH"),("BLOCK",(),"HIGH"),("BLOCK",["CREDIT_CARD"],"CRITICAL")]:
   self.assertEqual(severity_for(ev("x",d,t)),s,(d,t))
 def test_api_ingest(self):
  with tempfile.TemporaryDirectory() as t:
   p=str(Path(t)/"t.db"); initialize_database(p); c=create_app(p,"s").test_client()
   self.assertEqual(c.post("/api/v1/events",json=ev("e0")).status_code,401)
   c.post("/api/v1/auth/setup",json={"username":"admin","password":"Strong-password-2026"})
   c.post("/api/v1/auth/login",json={"username":"admin","password":"Strong-password-2026"})
   self.assertIsNone(c.post("/api/v1/events",json=ev("e1","ALLOW")).get_json()["data"]["incident_id"])
   self.assertIsNotNone(c.post("/api/v1/events",json=ev("e2","BLOCK",["CREDIT_CARD"])).get_json()["data"]["incident_id"])
   self.assertIsNone(c.post("/api/v1/events",json=ev("e2","BLOCK",["CREDIT_CARD"])).get_json()["data"]["incident_id"])  # duplicate
   self.assertEqual(c.post("/api/v1/events",json={**ev("e3"),"findings_metadata":{"raw":"x"}}).status_code,400)
   inc=c.get("/api/v1/incidents").get_json()["data"]
   self.assertEqual([(i["event_id"],i["severity"]) for i in inc],[("e2","CRITICAL")])
 def test_resend_heals_missing_incident(self):
  with tempfile.TemporaryDirectory() as t:
   p=str(Path(t)/"t.db"); initialize_database(p)
   with mock.patch("server.auto_incidents.create_incident",side_effect=RuntimeError("crash")):
    with self.assertRaises(RuntimeError): record_with_incident(ev("e1","BLOCK"),p)  # event saved, incident lost
   self.assertIsNotNone(record_with_incident(ev("e1","BLOCK"),p))  # resend heals
   self.assertIsNone(record_with_incident(ev("e1","BLOCK"),p))  # no second incident
   self.assertIsNone(record_with_incident(ev("e2","ALLOW"),p)); self.assertIsNone(record_with_incident(ev("e2","BLOCK"),p))  # resend can't change a stored event
if __name__=="__main__": unittest.main()
