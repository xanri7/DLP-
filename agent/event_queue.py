"""Durable queue for metadata-only Agent event reports while the Server is unavailable."""
import json
import logging
import os
import tempfile
import threading
from pathlib import Path

logger=logging.getLogger(__name__)

class PendingEventQueue:
    def __init__(self,path,max_items=10000):
        self.path=Path(path)
        self.max_items=max_items
        self._lock=threading.Lock()

    def _read(self):
        try:
            data=json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data,list):
                raise ValueError("Pending event queue must be a JSON list")
            return data
        except FileNotFoundError:
            return []

    def _write(self,items):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        fd,temp=tempfile.mkstemp(prefix="events-",suffix=".json",dir=str(self.path.parent))
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as stream:
                json.dump(items,stream,separators=(",",":"),sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp,self.path)
            try: os.chmod(self.path,0o600)
            except OSError: pass
        except Exception:
            try: os.unlink(temp)
            except OSError: pass
            raise

    def add(self,report,enforcement_status):
        """Persist only the metadata report; raw clipboard/file content is never queued."""
        with self._lock:
            items=self._read()
            if any(x.get("report",{}).get("event_id")==report.get("event_id") for x in items):
                return
            if len(items)>=self.max_items:
                logger.error("Pending event queue is full; event not queued id=%s",report.get("event_id"))
                return
            items.append({"report":report,"enforcement_status":enforcement_status})
            self._write(items)

    def flush(self,client):
        """Send in order. A retry is safe because Server event IDs are idempotent."""
        sent=0
        while True:
            with self._lock:
                items=self._read()
                if not items:
                    break
                item=items[0]
            try:
                event_id=item["report"]["event_id"]
                # Older queued reports may contain an integer policy version from
                # the database. The Server contract accepts only string or null.
                version=item["report"].get("policy_version")
                if version is not None and not isinstance(version,str):
                    item["report"]["policy_version"]=str(version)
                    with self._lock:
                        items=self._read()
                        for queued in items:
                            if queued.get("report",{}).get("event_id")==event_id:
                                queued["report"]["policy_version"]=str(version)
                        self._write(items)
                client.report_event(item["report"])
                client.report_enforcement(event_id,item["enforcement_status"])
            except Exception:
                logger.warning("Pending event sync paused; will retry after reconnect",exc_info=True)
                break
            with self._lock:
                items=self._read()
                self._write([x for x in items if x.get("report",{}).get("event_id")!=event_id])
            sent+=1
        if sent:
            logger.info("Synchronized %d queued event(s) with Server",sent)
        return sent

    def __len__(self):
        with self._lock:
            return len(self._read())
