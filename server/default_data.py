"""Phase 2: seed default sensitive types and a default policy. Safe to run twice."""
from server.policies.policy_manager import create_policy,get_policies
from server.policies.rule_manager import create_sensitive_type,list_sensitive_types,create_rule
TYPES=[("EMAIL_ADDRESS","Email address",r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
       ("PHONE_NUMBER","Phone number",r"(?<!\w)(?:\+?\d[\d\s().-]{5,}\d)(?!\w)"),
       ("CREDIT_CARD","Credit card number",r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")]
POLICY="Default Protection"
def seed(db_path=None):
    have={t["code"]:t["sensitive_type_id"] for t in list_sensitive_types(db_path)}
    for code,name,rx in TYPES:
        if code not in have: have[code]=create_sensitive_type(code,name,regex=rx,is_custom=False,db_path=db_path)
    if any(p["name"]==POLICY for p in get_policies(db_path)): return False
    pid=create_policy(POLICY,"Alert on any detected sensitive data",db_path=db_path)
    create_rule(pid,"Alert on credit cards","ALERT",sensitive_type_id=have["CREDIT_CARD"],priority=1,db_path=db_path)
    return True
if __name__=="__main__":
    from server.database.connection import initialize_database
    initialize_database(); print("Seeded." if seed() else "Already seeded.")
