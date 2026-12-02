import tempfile,unittest
from pathlib import Path
from server.database.connection import initialize_database
from server.default_data import seed
from server.policies.policy_manager import get_policies
from server.policies.policy_engine import evaluate_event
from server.policies.rule_manager import list_sensitive_types
class DefaultDataTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.path=str(Path(self.tmp.name)/"t.db"); initialize_database(self.path)
 def tearDown(self): self.tmp.cleanup()
 def test_seed_once_and_works(self):
  self.assertTrue(seed(self.path)); self.assertFalse(seed(self.path))
  self.assertEqual(len(list_sensitive_types(self.path)),3); self.assertEqual(len(get_policies(self.path)),1)
  pid=get_policies(self.path)[0]["policy_id"]
  r=evaluate_event(pid,{"event_type":"COPY","channel":"CLIPBOARD","findings_metadata":{"sensitive_types":["CREDIT_CARD"]}},self.path)
  self.assertEqual((r["decision"],r["reason"]),("ALERT","RULE_MATCH"))
if __name__=="__main__": unittest.main()
