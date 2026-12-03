import os,stat,tempfile,unittest
from pathlib import Path
from unittest import mock
from server.database.connection import initialize_database
from server.api_routes import create_app
from server.secret_key import load_secret_key
class SecretKeyTests(unittest.TestCase):
 def test_key_persists_and_session_survives_restart(self):
  with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ,{"NEON_SECRET_KEY":""}):
   p=str(Path(t)/"t.db"); initialize_database(p)
   k=load_secret_key(p); self.assertEqual(k,load_secret_key(p)); self.assertEqual(len(k),64)
   self.assertEqual(stat.S_IMODE((Path(t)/".env.secret_key").stat().st_mode),0o600)
   c=create_app(p).test_client()
   c.post("/api/v1/auth/setup",json={"username":"admin","password":"Strong-password-2026"})
   c.post("/api/v1/auth/login",json={"username":"admin","password":"Strong-password-2026"})
   cookie=c.get_cookie("session").value
   c2=create_app(p).test_client(); c2.set_cookie("session",cookie)  # "restarted" server, same cookie
   self.assertEqual(c2.get("/api/v1/policies").status_code,200)
 def test_env_wins(self):
  with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ,{"NEON_SECRET_KEY":"from-env-key"}):
   self.assertEqual(load_secret_key(str(Path(t)/"t.db")),"from-env-key"); self.assertFalse((Path(t)/".env.secret_key").exists())
if __name__=="__main__": unittest.main()
