import tempfile,unittest
from pathlib import Path
from flask import Flask,request
from server.database.connection import initialize_database
from server.api_routes import create_app
from server.login_limit import attach_login_limit
PW="Strong-password-2026"
class LoginLimitTests(unittest.TestCase):
 def test_lockout_per_ip_and_reset(self):
  with tempfile.TemporaryDirectory() as t:
   p=str(Path(t)/"t.db"); initialize_database(p); c=create_app(p,"s").test_client()
   c.post("/api/v1/auth/setup",json={"username":"admin","password":PW})
   login=lambda pw,ip="1.1.1.1": c.post("/api/v1/auth/login",json={"username":"admin","password":pw},environ_base={"REMOTE_ADDR":ip})
   for _ in range(4): self.assertEqual(login("wrong-password-x").status_code,401)
   self.assertEqual(login(PW).status_code,200)  # success clears the counter
   for _ in range(5): login("wrong-password-x")
   r=login(PW); self.assertEqual((r.status_code,r.get_json()["error"]["code"]),(429,"too_many_attempts")); self.assertIn("Retry-After",r.headers)
   self.assertEqual(login(PW,"2.2.2.2").status_code,200)  # other IPs are not locked
 def test_lock_expires(self):
  now=[0.0]; app=Flask(__name__); attach_login_limit(app,max_fails=2,window=60,clock=lambda: now[0])
  app.post("/api/v1/auth/login")(lambda: ("",200 if request.get_json()["password"]=="ok" else 401))
  c=app.test_client(); login=lambda pw: c.post("/api/v1/auth/login",json={"username":"a","password":pw}).status_code
  login("x"); login("x"); self.assertEqual(login("ok"),429)
  now[0]=61; self.assertEqual(login("ok"),200)
if __name__=="__main__": unittest.main()
