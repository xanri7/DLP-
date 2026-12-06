"""Phase 12: sensitive types and rules drawn from real leaks. Safe to run twice: python -m server.real_world_rules"""
from server.default_data import seed as seed_defaults
from server.policies.policy_manager import create_policy,get_policies
from server.policies.rule_manager import create_sensitive_type,list_sensitive_types,create_rule
TYPES=[  # (code, name, why, regex)
 ("PRIVATE_KEY","Private key","Stolen server keys give full access",r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
 ("AWS_ACCESS_KEY","AWS access key","Uber 2016: AWS keys found in a code repo exposed data of 57M people",r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
 ("GITHUB_TOKEN","GitHub token","Toyota 2022: an access key sat public on GitHub for about 5 years",r"\bgh[pousr]_[A-Za-z0-9]{36}\b"),
 ("DB_CONNECTION_STRING","Database URL with password","Connection strings carry the DB password in clear text",r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?)://[^\s:/@]+:[^\s@/]+@"),
 ("PASSWORD_ASSIGNMENT","Password in text","Passwords pasted into chats, tickets and AI tools",r"(?i)\b(?:password|passwd|pwd)\s*[:=]\s*\S{4,}"),
 ("IQ_IBAN","Iraqi IBAN","Bank account numbers used in fraud",r"\bIQ\d{2}[A-Z]{4}\d{15}\b"),
 ("IQ_PHONE","Iraqi mobile number","Customer phone lists are sold and leaked",r"(?<!\d)(?:\+964|00964|0)7[3-9]\d{8}(?!\d)")]
POLICY="Real-World Protection"
RULES=[  # (name, action, type code or None, extra filters, priority)
 ("Block private keys","BLOCK","PRIVATE_KEY",{},1),
 ("Block AWS keys","BLOCK","AWS_ACCESS_KEY",{},2),
 ("Block GitHub tokens","BLOCK","GITHUB_TOKEN",{},3),
 ("Block database URLs with passwords","BLOCK","DB_CONNECTION_STRING",{},4),
 ("Block card numbers (PCI DSS)","BLOCK","CREDIT_CARD",{},5),
 ("Alert on paste into AI chat tools (Samsung 2023)","ALERT",None,{"event_type":"PASTE","destination_type":"GENAI"},6),
 ("Alert on passwords in text","ALERT","PASSWORD_ASSIGNMENT",{},10),
 ("Alert on Iraqi IBANs","ALERT","IQ_IBAN",{},20),
 ("Alert on Iraqi phone numbers","ALERT","IQ_PHONE",{},30),
 ("Alert on email addresses","ALERT","EMAIL_ADDRESS",{},40),
 ("Alert on any copy to USB (Snowden)","ALERT",None,{"channel":"USB"},50)]
def seed(db_path=None):
    seed_defaults(db_path)
    have={t["code"]:t["sensitive_type_id"] for t in list_sensitive_types(db_path)}
    for code,name,why,rx in TYPES:
        if code not in have: have[code]=create_sensitive_type(code,name,why,regex=rx,is_custom=False,db_path=db_path)
    if any(p["name"]==POLICY for p in get_policies(db_path)): return False
    pid=create_policy(POLICY,"Rules based on real data leaks; anything else is allowed",default_action="ALLOW",db_path=db_path)
    for name,action,code,extra,prio in RULES:
        create_rule(pid,name,action,sensitive_type_id=have[code] if code else None,priority=prio,db_path=db_path,**extra)
    return True
if __name__=="__main__":
    from server.database.connection import initialize_database
    initialize_database(); print("Seeded." if seed() else "Already seeded.")
