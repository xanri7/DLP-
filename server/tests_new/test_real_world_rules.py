import re,tempfile,unittest
from pathlib import Path
from server.database.connection import initialize_database
from server.policies.policy_manager import get_policies
from server.policies.policy_engine import evaluate_event
from server.real_world_rules import TYPES,seed
from server.safe_regex import check_regex
RX={code:re.compile(rx) for code,_,_,rx in TYPES}
class RealWorldRulesTests(unittest.TestCase):
 def test_patterns(self):
  for code,hit,miss in [("PRIVATE_KEY","-----BEGIN RSA PRIVATE KEY-----","-----BEGIN PUBLIC KEY-----"),
                        ("AWS_ACCESS_KEY","id=AKIAIOSFODNN7EXAMPLE","AKIA123"),
                        ("GITHUB_TOKEN","ghp_"+"a1B2"*9,"ghp_short"),
                        ("DB_CONNECTION_STRING","postgres://app:s3cret@db:5432/x","postgres://db:5432/x"),
                        ("PASSWORD_ASSIGNMENT","Password: Hunter22","password reset link"),
                        ("IQ_IBAN","IQ98NBIQ850123456789012","IQ98NBIQ8501"),
                        ("IQ_PHONE","call 07701234567 or +9647801234567","07201234567 or 0770123456")]:
   self.assertTrue(RX[code].search(hit),code); self.assertFalse(RX[code].search(miss),code)
  for code,_,_,rx in TYPES: self.assertIsNone(check_regex(rx),code)  # our own patterns pass the ReDoS guard
 def test_seed_and_decisions(self):
  with tempfile.TemporaryDirectory() as t:
   p=str(Path(t)/"t.db"); initialize_database(p)
   self.assertTrue(seed(p)); self.assertFalse(seed(p))  # idempotent
   pid=next(x["policy_id"] for x in get_policies(p) if x["name"]=="Real-World Protection")
   d=lambda types=(),**kw: evaluate_event(pid,{"channel":kw.pop("channel","CLIPBOARD"),"event_type":kw.pop("event_type","COPY"),"findings_metadata":{"sensitive_types":list(types),**kw}},p)["decision"]
   self.assertEqual(d(["PRIVATE_KEY","EMAIL_ADDRESS"]),"BLOCK")  # most important rule wins
   self.assertEqual(d(["IQ_PHONE"]),"ALERT"); self.assertEqual(d(),"ALLOW")
   self.assertEqual(d(event_type="PASTE",destination_type="GENAI"),"ALERT"); self.assertEqual(d(channel="USB"),"ALERT")
if __name__=="__main__": unittest.main()
