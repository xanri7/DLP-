import logging
import pyperclip
logger=logging.getLogger(__name__)

def apply_decision(event, decision, enforce_clipboard_block=False):
    if decision.get("mode")!="ENFORCE" or decision.get("decision")!="BLOCK":
        return "NOT_APPLIED"
    if event.channel=="CLIPBOARD":
        if not enforce_clipboard_block:
            return "UNKNOWN"
        try:
            # Do not erase a newer value copied after this event was captured.
            if pyperclip.paste()==event.content:
                pyperclip.copy("")
                return "APPLIED"
            return "UNKNOWN"
        except Exception:
            logger.exception("Clipboard clearing failed")
            return "FAILED"
    # User-mode polling detects USB file writes after the OS has completed them.
    if event.channel=="USB":
        return "UNKNOWN"
    return "NOT_APPLIED"
