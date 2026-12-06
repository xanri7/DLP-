"""Validated cache of policies supplied by the Server; never an independent policy editor."""
import json
import os
import re
import tempfile
from pathlib import Path

ACTIONS={"ALLOW","ALERT","BLOCK"}
_RANK={"NO_MATCH":0,"ALLOW":1,"ALERT":2,"BLOCK":3}

def validate_bundle(document):
    if not isinstance(document,dict) or not isinstance(document.get("version"),str):
        raise ValueError("Invalid Server policy document")
    if not isinstance(document.get("policies"),list) or not isinstance(document.get("sensitive_types"),list):
        raise ValueError("Policy document must contain policies and sensitive_types")
    for item in document["sensitive_types"]:
        if not isinstance(item,dict) or not isinstance(item.get("code"),str):
            raise ValueError("Invalid sensitive type")
        pattern=item.get("pattern")
        if pattern is not None:
            if not isinstance(pattern,str) or len(pattern)>200:
                raise ValueError("Invalid sensitive-type pattern")
            re.compile(pattern)
    for policy in document["policies"]:
        if not isinstance(policy,dict) or not policy.get("policy_id"):
            raise ValueError("Invalid policy")
        if policy.get("mode") not in {"MONITOR","ENFORCE"} or policy.get("default_action") not in ACTIONS:
            raise ValueError("Invalid policy mode or default action")
        if not isinstance(policy.get("rules"),list):
            raise ValueError("Invalid policy rules")
        for rule in policy["rules"]:
            if not isinstance(rule,dict) or rule.get("action") not in ACTIONS:
                raise ValueError("Invalid policy rule")
            if type(rule.get("priority",100)) is not int:
                raise ValueError("Invalid policy priority")
    return document

class PolicyCache:
    def __init__(self,path):
        self.path=Path(path)
        self.bundle=None
        self.load()

    @property
    def version(self):
        return self.bundle.get("version") if self.bundle else None

    def load(self):
        try:
            self.bundle=validate_bundle(json.loads(self.path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            self.bundle=None
        except (OSError,ValueError,json.JSONDecodeError,re.error):
            self.bundle=None
        return self.bundle

    def update(self,document):
        document=validate_bundle(document)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        fd,temp=tempfile.mkstemp(prefix="policy-",suffix=".json",dir=str(self.path.parent))
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as stream:
                json.dump(document,stream,separators=(",",":"),sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp,self.path)
            try: os.chmod(self.path,0o600)
            except OSError: pass
        except Exception:
            try: os.unlink(temp)
            except OSError: pass
            raise
        self.bundle=document

    def evaluate(self,event,findings):
        """Offline fallback matching the Server policy engine's priority and strictest-action semantics."""
        if not self.bundle or not self.bundle["policies"]:
            return {"decision":"ALERT","policy_id":None,"enforcement_required":False,
                    "reason":"NO_CACHED_POLICY","policy_version":self.version,"matched_rule_id":None}
        metadata=dict(event.metadata)
        metadata.update(findings)
        best={"decision":"NO_MATCH","policy_id":None,"enforcement_required":False,
              "reason":"NO_MATCH","policy_version":self.version,"matched_rule_id":None}
        for policy in self.bundle["policies"]:
            decision=policy["default_action"]
            matched=None
            for rule in sorted(policy["rules"],key=lambda r:(r.get("priority",100),r.get("created_at",""),r.get("rule_id",""))):
                if not rule.get("enabled",True): continue
                if rule.get("event_type","*")!="*" and rule["event_type"].casefold()!=event.event_type.casefold(): continue
                if rule.get("channel","*")!="*" and rule["channel"].casefold()!=event.channel.casefold(): continue
                if rule.get("file_extension") and rule["file_extension"].lower().lstrip(".")!=str(metadata.get("file_extension","")).lower().lstrip("."): continue
                if rule.get("destination_type") and rule["destination_type"].casefold()!=str(metadata.get("destination_type","")).casefold(): continue
                if rule.get("sensitive_type") and rule["sensitive_type"] not in metadata.get("sensitive_types",[]): continue
                if rule.get("source_pattern"):
                    try:
                        if not re.search(rule["source_pattern"],str(metadata.get("source_pattern_id",""))): continue
                    except re.error:
                        continue
                decision=rule["action"]; matched=rule.get("rule_id"); break
            candidate={"decision":decision,"policy_id":policy["policy_id"],
                "enforcement_required":policy["mode"]=="ENFORCE" and decision=="BLOCK",
                "reason":"RULE_MATCH" if matched else "DEFAULT_ACTION",
                "policy_version":policy.get("version"),"matched_rule_id":matched}
            if (_RANK[candidate["decision"]],candidate["enforcement_required"])>(_RANK[best["decision"]],best["enforcement_required"]):
                best=candidate
        return best
