"""Clipboard polling channel; raw content stays local."""
import logging
import time
import uuid
from datetime import datetime,timezone
import pyperclip
if __package__ == "agent.channels":
    from ..contracts import ChannelEvent
else:
    from contracts import ChannelEvent

logger=logging.getLogger(__name__)

def read_clipboard():
    try: return pyperclip.paste() or ""
    except Exception:
        logger.debug("Clipboard unavailable",exc_info=True)
        return None

def create_clipboard_event(content):
    return ChannelEvent(event_id=str(uuid.uuid4()),channel="CLIPBOARD",event_type="COPY",
        timestamp=datetime.now(timezone.utc).isoformat(),content_type="TEXT",
        content_length=len(content),content=content,metadata={"clipboard_char_count":len(content)})

def monitor_clipboard(stop_event=None,interval=1.0):
    previous=None
    while stop_event is None or not stop_event.is_set():
        current=read_clipboard()
        if current is not None and current!=previous:
            if current: yield create_clipboard_event(current)
            previous=current
        if stop_event is None: time.sleep(interval)
        else: stop_event.wait(interval)
