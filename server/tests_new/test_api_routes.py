import tempfile,unittest
from pathlib import Path
from server.database.connection import initialize_database
from server.api_routes import create_app
class ApiTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); p=str(Path(self.tmp.name)/"t.db"); initialize_database(p)
  self.c=create_app(p,"test-secret").test_client()
 def tearDown(self): self.tmp.cleanup()
 def login(self):
  self.c.post("/api/v1/auth/setup",json={"username":"admin","password":"Strong-password-2026"})
  self.assertEqual(self.c.post("/api/v1/auth/login",json={"username":"admin","password":"Strong-password-2026"}).status_code,200)
 def test_requires_login(self):
  self.assertEqual(self.c.get("/api/v1/policies").status_code,401)
  self.assertEqual(self.c.post("/api/v1/auth/login",json={"username":"x","password":"y"}).status_code,401)
 def test_policy_rule_evaluate_flow(self):
  self.login()
  pid=self.c.post("/api/v1/policies",json={"name":"P","mode":"ENFORCE"}).get_json()["data"]["policy_id"]
  self.assertEqual(self.c.post(f"/api/v1/policies/{pid}/rules",json={"name":"R","action":"BLOCK","channel":"USB"}).status_code,201)
  r=self.c.post(f"/api/v1/policies/{pid}/evaluate",json={"event_type":"COPY","channel":"USB"}).get_json()["data"]
  self.assertEqual((r["decision"],r["enforcement_required"]),("BLOCK",True))
  self.assertEqual(self.c.patch(f"/api/v1/policies/{pid}",json={"enabled":False}).get_json()["data"]["enabled"],0)
 def test_errors(self):
  self.login()
  self.assertEqual(self.c.post("/api/v1/policies",json={"name":"P","mode":"BAD"}).status_code,400)
  self.assertEqual(self.c.post("/api/v1/policies",json={"name":"P","db_path":"/tmp/x.db"}).status_code,400)
  self.assertEqual(self.c.post("/api/v1/policies",data="name=P").status_code,400)
  self.assertEqual(self.c.delete("/api/v1/policies/nope",json={}).status_code,404)
  self.assertEqual(self.c.get("/api/v1/incidents").get_json()["data"],[])
if __name__=="__main__": unittest.main()
