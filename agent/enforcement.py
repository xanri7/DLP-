import logging
import pyperclip
logger=logging.getLogger(__name__)

def apply_decision(event, decision, enforce_clipboard_block=False):
    if decision.get("mode")!="ENFORCE" or decision.get("decision")!="BLOCK":
        return "NOT_APPLIED"
    if event.channel=="CLIPBOARD" and enforce_clipboard_block:
        try:
            if pyperclip.paste()==event.content:
                pyperclip.copy("")
                return "APPLIED"
            return "UNKNOWN"
        except Exception:
            logger.exception("Clipboard clearing failed")
            return "FAILED"
    # User-mode polling observes USB writes after they occur; it cannot block them.
    return "UNKNOWN" if event.channel=="USB" else "NOT_APPLIED"
