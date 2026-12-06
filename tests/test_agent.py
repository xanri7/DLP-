import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from agent.policy import PolicyCache,validate_bundle
from agent.detection import analyze_event
from agent.enforcement import apply_decision
from agent.main import build_event_report, process_event
from agent.event_queue import PendingEventQueue
from common.contracts import ChannelEvent

DOC={"version":"abc123","sensitive_types":[{"code":"AWS_ACCESS_KEY","name":"AWS key","pattern":r"\bAKIA[0-9A-Z]{16}\b"}],
"policies":[{"policy_id":"p1","mode":"ENFORCE","default_action":"ALLOW","version":1,
"rules":[{"rule_id":"r1","priority":1,"event_type":"*","channel":"*",
"sensitive_type":"AWS_ACCESS_KEY","action":"BLOCK"}]}]}

class AgentTests(unittest.TestCase):
    def make_event(self,channel="CLIPBOARD",content="AKIA1234567890ABCDEF",metadata=None):
        return ChannelEvent("evt1",channel,"COPY" if channel=="CLIPBOARD" else "FILE_WRITE",
            "2026-12-06T00:00:00Z","TEXT",len(content),content,metadata or {})

    def test_server_document_validation(self):
        self.assertEqual(validate_bundle(DOC)["version"],"abc123")
        with self.assertRaises(ValueError): validate_bundle({"version":1})

    def test_server_patterns_drive_detection(self):
        result=analyze_event(self.make_event(),DOC)
        self.assertEqual(result["sensitive_types"],["AWS_ACCESS_KEY"])

    def test_policy_cache_and_offline_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache=PolicyCache(Path(tmp)/"policy.json")
            cache.update(DOC)
            loaded=PolicyCache(Path(tmp)/"policy.json")
            result=loaded.evaluate(self.make_event(),analyze_event(self.make_event(),loaded.bundle))
            self.assertEqual(result["decision"],"BLOCK")
            self.assertTrue(result["enforcement_required"])

    def test_clipboard_block_clears_matching_value(self):
        event=self.make_event()
        decision={"decision":"BLOCK","enforcement_required":True}
        with patch("agent.enforcement.pyperclip.paste",return_value=event.content), \
             patch("agent.enforcement.pyperclip.copy") as copy:
            self.assertEqual(apply_decision(event,decision), "APPLIED")
            copy.assert_called_once_with("")

    def test_usb_block_removes_only_verified_removable_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"secret.txt"; path.write_text("secret")
            stat=path.stat()
            event=self.make_event("USB","secret",{"source_path":str(path),
                "file_size_bytes":stat.st_size,"file_mtime_ns":stat.st_mtime_ns})
            with patch("agent.enforcement.is_removable_path",return_value=True):
                result=apply_decision(event,{"decision":"BLOCK","enforcement_required":True},
                                      enforce_usb_removal=True)
            self.assertEqual(result,"APPLIED")
            self.assertFalse(path.exists())


    def test_agent_decision_is_authoritative_even_if_server_disagrees(self):
        class ConflictingServer:
            def report_event(self, report):
                self.report=report
                return {"decision":"ALLOW","enforcement_required":False}
            def report_enforcement(self,event_id,status):
                self.status=status
        with tempfile.TemporaryDirectory() as tmp:
            cache=PolicyCache(Path(tmp)/"policy.json"); cache.update(DOC)
            event=self.make_event()
            client=ConflictingServer()
            config=SimpleNamespace(enforce_clipboard_block=False,enforce_usb_removal=True)
            with patch("agent.main.apply_decision",return_value="APPLIED") as apply:
                result=process_event(event,cache,client,config)
            self.assertEqual(result["decision"]["decision"],"BLOCK")
            self.assertEqual(client.report["decision"],"BLOCK")
            self.assertEqual(client.status,"APPLIED")
            apply.assert_called_once()


    def test_pending_event_queue_survives_disconnect_and_flushes_on_reconnect(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"pending.json"
            queue=PendingEventQueue(path)
            report={"event_id":"offline-1","findings_metadata":{"sensitive_types":["AWS_ACCESS_KEY"]}}
            queue.add(report,"APPLIED")
            self.assertEqual(len(queue),1)
            class Offline:
                def report_event(self,report): raise RuntimeError("offline")
                def report_enforcement(self,event_id,status): raise AssertionError("must not be called")
            self.assertEqual(queue.flush(Offline()),0)
            self.assertEqual(len(PendingEventQueue(path)),1)
            class Online:
                def __init__(self): self.sent=[]
                def report_event(self,report): self.sent.append(("event",report["event_id"]))
                def report_enforcement(self,event_id,status): self.sent.append(("status",event_id,status))
            client=Online()
            self.assertEqual(queue.flush(client),1)
            self.assertEqual(client.sent,[("event","offline-1"),("status","offline-1","APPLIED")])
            self.assertEqual(len(queue),0)

    def test_report_never_contains_raw_content_or_local_path(self):
        event=self.make_event("USB","secret",{"source_path":"E:\\secret.txt",
            "file_extension":"txt","file_size":6})
        report=build_event_report(event,{"sensitive_types":["PRIVATE_KEY"],
            "matched_pattern_ids":["PRIVATE_KEY_SERVER_PATTERN"],"detection_count":1,
            "source_pattern_id":"PRIVATE_KEY_SERVER_PATTERN"},
            {"decision":"BLOCK","policy_id":"p1","policy_version":"v1",
             "matched_rule_id":"r1","enforcement_required":True})
        self.assertNotIn("content",report)
        self.assertNotIn("source_path",str(report))
        self.assertNotIn("secret",str(report))

if __name__=="__main__":
    unittest.main()
