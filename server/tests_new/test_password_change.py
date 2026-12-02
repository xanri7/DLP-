import tempfile,unittest
from pathlib import Path
from server.database.connection import initialize_database
from server.api_routes import create_app
OLD,NEW="Strong-password-2026","Brand-new-password-99"
class PasswordChangeTests(unittest.TestCase):
 def test_change_flow(self):
  with tempfile.TemporaryDirectory() as t:
   p=str(Path(t)/"t.db"); initialize_database(p); c=create_app(p,"s").test_client()
   login=lambda pw: c.post("/api/v1/auth/login",json={"username":"admin","password":pw}).status_code
   change=lambda cur,new: c.post("/api/v1/auth/password",json={"current_password":cur,"new_password":new}).status_code
   self.assertEqual(change(OLD,NEW),401)
   c.post("/api/v1/auth/setup",json={"username":"admin","password":OLD}); login(OLD)
   self.assertEqual(change("wrong-password-x",NEW),403)
   self.assertEqual(change(OLD,"short"),400)
   self.assertEqual(change(OLD,OLD),400)
   self.assertEqual(change(OLD,NEW),204)
   self.assertEqual(c.get("/api/v1/policies").status_code,401)  # logged out
   self.assertEqual(login(OLD),401); self.assertEqual(login(NEW),200)
   pw=[l for l in c.get("/api/v1/audit-logs").get_json()["data"] if l["details"]["path"]=="/api/v1/auth/password"][0]
   self.assertIsNotNone(pw["admin_id"])
if __name__=="__main__": unittest.main()
