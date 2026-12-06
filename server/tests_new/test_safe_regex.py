import tempfile,unittest
from pathlib import Path
from server.database.connection import initialize_database
from server.api_routes import create_app
from server.default_data import TYPES
from server.safe_regex import check_regex
class SafeRegexTests(unittest.TestCase):
 def test_check(self):
  for bad in [r"(a+)+$",r"(\w*)*",r"(a|aa)+",r"(x+){2,}",r"(a)\1","a"*201,r"([a-z"]: self.assertIsNotNone(check_regex(bad),bad)
  self.assertIn("too slow",check_regex(r"\d+\d+\d+\d+x"))  # no nested group, so only the timed run catches it
  for good in [None,"",r"^SRC_\d+$",r"(jpg|png)",r"(ab)+",*[rx for _,_,rx in TYPES]]: self.assertIsNone(check_regex(good),good)
 def test_api_rejects_unsafe_rule(self):
  with tempfile.TemporaryDirectory() as t:
   p=str(Path(t)/"t.db"); initialize_database(p); c=create_app(p,"s").test_client()
   c.post("/api/v1/auth/setup",json={"username":"admin","password":"Strong-password-2026"})
   c.post("/api/v1/auth/login",json={"username":"admin","password":"Strong-password-2026"})
   pid=c.post("/api/v1/policies",json={"name":"P"}).get_json()["data"]["policy_id"]
   r=c.post(f"/api/v1/policies/{pid}/rules",json={"name":"R","action":"ALERT","source_pattern":"(a+)+$"})
   self.assertEqual((r.status_code,r.get_json()["error"]["code"]),(400,"unsafe_regex"))
   self.assertEqual(c.post(f"/api/v1/policies/{pid}/rules",json={"name":"R","action":"ALERT","source_pattern":r"^SRC_\d+$"}).status_code,201)
if __name__=="__main__": unittest.main()
