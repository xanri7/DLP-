"""Phase 5: reject admin regexes that can hang the policy engine (ReDoS) before they are saved."""
import re,subprocess,sys
from flask import jsonify,request
MAX_LEN=200; TIMEOUT=2
# A group that has an inner quantifier or alternation and is itself repeated: (a+)+, (\w*)*, (a|aa)+, (x+){2,}
_NESTED=re.compile(r"\((?:[^()\\]|\\.)*(?:[+*}|])(?:[^()\\]|\\.)*\)[+*{]")
# Stress run: long runs of each probe char ending in a mismatch, the input shape that makes backtracking blow up
_PROBE="import re,sys\np=re.compile(sys.argv[1])\nfor ch in sys.argv[2]:\n for s in (ch*3000+'!',(ch+' ')*1500+'!'): p.search(s)"
def _too_slow(p):
    chars="".join(dict.fromkeys("a1 .@-_A/"+"".join(c for c in p if c.isprintable())))[:24]
    try: subprocess.run([sys.executable,"-I","-c",_PROBE,p,chars],timeout=TIMEOUT,capture_output=True); return False
    except subprocess.TimeoutExpired: return True  # run() kills the child on timeout
def check_regex(p):
    if p is None or p=="": return None
    if not isinstance(p,str) or len(p)>MAX_LEN: return f"Regex must be a string of at most {MAX_LEN} characters"
    if _NESTED.search(p): return "Regex has a repeated group with an inner quantifier (ReDoS risk)"
    if re.search(r"\\[1-9]",p): return "Back-references are not allowed"
    try: re.compile(p)
    except re.error as e: return f"Invalid regex: {e}"
    if _too_slow(p): return f"Regex is too slow on long input (over {TIMEOUT}s), ReDoS risk"
    return None
def attach_regex_guard(app):
    @app.before_request
    def guard():
        b=request.get_json(silent=True) if request.is_json and request.method in ("POST","PATCH") else None
        if isinstance(b,dict):
            for k in ("source_pattern","regex"):
                msg=check_regex(b.get(k))
                if msg: return jsonify(error={"code":"unsafe_regex","message":msg}),400
