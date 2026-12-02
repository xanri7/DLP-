"""Phase 5: reject admin regexes that can hang the policy engine (ReDoS) before they are saved."""
import re
from flask import jsonify,request
MAX_LEN=200
# A group that has an inner quantifier or alternation and is itself repeated: (a+)+, (\w*)*, (a|aa)+, (x+){2,}
_NESTED=re.compile(r"\((?:[^()\\]|\\.)*(?:[+*}|])(?:[^()\\]|\\.)*\)[+*{]")
# shortcut: heuristic, catches classic catastrophic patterns only; upgrade to the `regex` module with timeout if rules get complex
def check_regex(p):
    if p is None or p=="": return None
    if not isinstance(p,str) or len(p)>MAX_LEN: return f"Regex must be a string of at most {MAX_LEN} characters"
    if _NESTED.search(p): return "Regex has a repeated group with an inner quantifier (ReDoS risk)"
    if re.search(r"\\[1-9]",p): return "Back-references are not allowed"
    try: re.compile(p)
    except re.error as e: return f"Invalid regex: {e}"
    return None
def attach_regex_guard(app):
    @app.before_request
    def guard():
        b=request.get_json(silent=True) if request.is_json and request.method in ("POST","PATCH") else None
        if isinstance(b,dict):
            for k in ("source_pattern","regex"):
                msg=check_regex(b.get(k))
                if msg: return jsonify(error={"code":"unsafe_regex","message":msg}),400
