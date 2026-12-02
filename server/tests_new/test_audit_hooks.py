import tempfile,unittest
from pathlib import Path
from server.database.connection import initialize_database
from server.api_routes import create_app
class AuditTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); p=str(Path(self.tmp.name)/"t.db"); initialize_database(p)
  self.c=create_app(p,"test-secret").test_client()
 def tearDown(self): self.tmp.cleanup()
 def test_writes_and_failed_logins_are_audited(self):
  self.assertEqual(self.c.get("/api/v1/audit-logs").status_code,401)
  self.c.post("/api/v1/auth/setup",json={"username":"admin","password":"Strong-password-2026"})
  self.c.post("/api/v1/auth/login",json={"username":"admin","password":"wrong-password-1"})
  self.c.post("/api/v1/auth/login",json={"username":"admin","password":"Strong-password-2026"})
  pid=self.c.post("/api/v1/policies",json={"name":"P"}).get_json()["data"]["policy_id"]
  self.c.get("/api/v1/policies")
  logs=self.c.get("/api/v1/audit-logs").get_json()["data"]
  self.assertEqual(len(logs),4)  # setup, failed login, login, create — not the GET
  failed=[l for l in logs if l["action"]=="LOGIN_FAILED"][0]
  self.assertEqual(failed["details"]["username"],"admin"); self.assertNotIn("wrong-password-1",str(logs))
  created=[l for l in logs if l["target_id"]==pid][0]
  self.assertEqual((created["target_type"],created["admin_id"] is not None),("policies",True))
if __name__=="__main__": unittest.main()
