import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from agent.policy import PolicyCache,validate_bundle
from agent.detection import analyze_event

class AgentTests(unittest.TestCase):
    def setUp(self):
        self.bundle={"policy_id":"p1","version":1,"mode":"ENFORCE","default_action":"ALLOW",
            "rules":[{"rule_id":"r1","priority":1,"enabled":True,"event_type":"COPY",
            "channel":"CLIPBOARD","sensitive_type":"EMAIL_ADDRESS","action":"BLOCK"}]}
    def test_validation(self):
        self.assertIs(validate_bundle(self.bundle),self.bundle)
        with self.assertRaises(ValueError): validate_bundle({"version":0})
    def test_cache_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"policy.json"; cache=PolicyCache(path); cache.update(self.bundle)
            self.assertEqual(PolicyCache(path).bundle["version"],1)
            with self.assertRaises(ValueError): cache.update(dict(self.bundle,version=0))
    def test_rule_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache=PolicyCache(Path(tmp)/"policy.json"); cache.update(self.bundle)
            event=SimpleNamespace(event_type="COPY",channel="CLIPBOARD")
            self.assertEqual(cache.evaluate(event,{"sensitive_types":["EMAIL_ADDRESS"]})["decision"],"BLOCK")
    def test_detection_never_returns_raw_content(self):
        event=SimpleNamespace(event_id="1",channel="CLIPBOARD",content="user@example.com")
        result=analyze_event(event)
        self.assertIn("EMAIL_ADDRESS",result["sensitive_types"])
        self.assertNotIn("content",result)

if __name__=="__main__": unittest.main()
