"""Phase 10: keep the Flask session key across restarts (env NEON_SECRET_KEY, else a 0600 file next to the DB)."""
import os
from pathlib import Path
from server.config import DB_PATH
def load_secret_key(db_path=None):
    if os.environ.get("NEON_SECRET_KEY"): return os.environ["NEON_SECRET_KEY"]
    f=Path(db_path or DB_PATH).parent/".env.secret_key"  # name matches the repo's .env.* ignore rule
    f.parent.mkdir(parents=True,exist_ok=True)
    try:
        fd=os.open(f,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w") as out: out.write(os.urandom(32).hex())
    except FileExistsError: pass  # already created (maybe by another process): read it below
    key=f.read_text().strip()
    if len(key)<32: raise RuntimeError(f"Secret key file {f} is empty or too short; delete it to regenerate")
    return key
