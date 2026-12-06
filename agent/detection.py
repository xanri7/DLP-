"""Local scanning using sensitive-data patterns downloaded from the Server."""
import re

def _passes_luhn(value):
    digits=[int(c) for c in value if c.isdigit()]
    if not 13<=len(digits)<=19: return False
    total=0; parity=len(digits)%2
    for i,digit in enumerate(digits):
        if i%2==parity:
            digit*=2
            if digit>9: digit-=9
        total+=digit
    return total%10==0

def analyze_event(event,policy_document=None):
    content=event.content or ""
    if len(content)>2*1024*1024:
        content=content[:2*1024*1024]
    findings=[]
    matched=[]
    types=(policy_document or {}).get("sensitive_types",[])
    for item in types:
        code=item.get("code")
        pattern=item.get("pattern")
        if not code or not pattern: continue
        try:
            compiled=re.compile(pattern)
        except re.error:
            continue
        matches=list(compiled.finditer(content))
        if code=="CREDIT_CARD":
            matches=[m for m in matches if _passes_luhn(m.group())]
        if matches:
            findings.append(code)
            matched.append(code+"_SERVER_PATTERN")
    return {"event_id":event.event_id,"channel":event.channel,
            "sensitive_types":findings,"matched_pattern_ids":matched,
            "source_pattern_id":matched[0] if matched else "",
            "detection_count":len(findings)}
