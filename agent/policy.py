import json
import os
import tempfile
from pathlib import Path

ACTIONS = {"ALLOW", "ALERT", "BLOCK"}

def validate_bundle(bundle):
    required = {"policy_id", "version", "mode", "default_action", "rules"}
    if not isinstance(bundle, dict) or not required.issubset(bundle):
        raise ValueError("Invalid policy bundle")
    if type(bundle["version"]) is not int or bundle["version"] < 1:
        raise ValueError("Invalid policy version")
    if bundle["mode"] not in {"MONITOR", "ENFORCE"} or bundle["default_action"] not in ACTIONS:
        raise ValueError("Invalid policy mode/action")
    if not isinstance(bundle["rules"], list):
        raise ValueError("Invalid rules")
    for rule in bundle["rules"]:
        if not isinstance(rule, dict) or rule.get("action") not in ACTIONS:
            raise ValueError("Invalid rule")
    return bundle

class PolicyCache:
    def __init__(self, path):
        self.path = Path(path)
        self.bundle = None
        self.load()

    def load(self):
        try:
            self.bundle = validate_bundle(json.loads(self.path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            self.bundle = None
        except (OSError, ValueError, json.JSONDecodeError):
            self.bundle = None
        return self.bundle

    def update(self, bundle):
        bundle = validate_bundle(bundle)
        if self.bundle and bundle["policy_id"] == self.bundle["policy_id"] and bundle["version"] < self.bundle["version"]:
            raise ValueError("Policy rollback rejected")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=str(self.path.parent), prefix="policy-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(bundle, stream)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, self.path)
        except Exception:
            try: os.unlink(temp)
            except OSError: pass
            raise
        self.bundle = bundle

    def evaluate(self, event, findings):
        if not self.bundle:
            return {"decision":"ALERT","mode":"MONITOR","reason":"NO_POLICY","policy_version":None,"matched_rule_id":None}
        b = self.bundle
        meta = dict(event.metadata)
        meta.update(findings)
        for r in sorted(b["rules"], key=lambda x:x.get("priority",100)):
            if not r.get("enabled", True): continue
            if r.get("event_type","*").casefold() not in ("*",event.event_type.casefold()): continue
            if r.get("channel","*").casefold() not in ("*",event.channel.casefold()): continue
            sensitive_type = r.get("sensitive_type")
            if sensitive_type and sensitive_type not in meta.get("sensitive_types",[]): continue
            if r.get("file_extension") and r["file_extension"].lower().lstrip(".") != str(meta.get("file_extension","")).lower().lstrip("."): continue
            if r.get("destination_type") and r["destination_type"] != meta.get("destination_type"): continue
            return {"decision":r["action"],"mode":b["mode"],"reason":"RULE_MATCH","policy_version":b["version"],"matched_rule_id":r.get("rule_id")}
        return {"decision":b["default_action"],"mode":b["mode"],"reason":"DEFAULT_ACTION","policy_version":b["version"],"matched_rule_id":None}
