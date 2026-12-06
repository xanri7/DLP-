import tempfile,unittest
from datetime import datetime,timezone
from pathlib import Path
from server.database.connection import initialize_database
from server.api_routes import create_app
ev=lambda eid,d=None,types=(),typ="COPY": {"event_id":eid,"channel":"CLIPBOARD","event_type":typ,"event_timestamp":"2026-12-02T00:00:00Z","decision":d,"findings_metadata":{"sensitive_types":list(types)}}
class SearchTests(unittest.TestCase):
 def test_filters(self):
  with tempfile.TemporaryDirectory() as t:
   p=str(Path(t)/"t.db"); initialize_database(p); c=create_app(p,"s").test_client()
   self.assertEqual(c.get("/api/v1/search/events").status_code,401)
   c.post("/api/v1/auth/setup",json={"username":"admin","password":"Strong-password-2026"})
   c.post("/api/v1/auth/login",json={"username":"admin","password":"Strong-password-2026"})
   for e in (ev("e1","ALLOW"),ev("e2","BLOCK",["CREDIT_CARD"]),ev("e3","ALERT",["EMAIL_ADDRESS"],"PASTE")): c.post("/api/v1/events",json=e)
   ids=lambda q,k="events": sorted(x["event_id"] for x in c.get(f"/api/v1/search/{k}?{q}").get_json()["data"])
   self.assertEqual(ids(""),["e1","e2","e3"])
   self.assertEqual(ids("decision=BLOCK"),["e2"])
   self.assertEqual(ids("type=EMAIL_ADDRESS"),["e3"])
   self.assertEqual(ids("q=paste"),["e3"])
   today=datetime.now(timezone.utc).date().isoformat()  # received_at is UTC server time
   self.assertEqual(ids(f"from={today}&to={today}&decision=ALERT"),["e3"]); self.assertEqual(ids("to=2000-01-01"),[])
   self.assertEqual(ids("severity=CRITICAL","incidents"),["e2"]); self.assertEqual(ids("status=CLOSED","incidents"),[])
   for bad in ("events?decision=DROP","events?from=yesterday","incidents?severity=x"): self.assertEqual(c.get("/api/v1/search/"+bad).status_code,400)
   self.assertEqual(c.get("/api/v1/search/devices").status_code,404)
if __name__=="__main__": unittest.main()
