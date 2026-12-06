"""Endpoint response actions. These are user-mode mitigations, not kernel prevention."""
import logging
from pathlib import Path
import pyperclip
logger=logging.getLogger(__name__)

def is_removable_path(path):
    """Confirm the target is on a Windows drive currently classified as removable."""
    import ctypes
    import os
    if os.name!="nt": return False
    drive=Path(path).drive
    if not drive: return False
    root=drive+"\\"
    kernel32=ctypes.windll.kernel32
    kernel32.GetDriveTypeW.argtypes=[ctypes.c_wchar_p]
    kernel32.GetDriveTypeW.restype=ctypes.c_uint
    return kernel32.GetDriveTypeW(root)==2

def apply_decision(event,decision,enforce_clipboard_block=True,enforce_usb_removal=True):
    if not decision.get("enforcement_required") or decision.get("decision")!="BLOCK":
        return "NOT_APPLIED"
    if event.channel=="CLIPBOARD":
        if not enforce_clipboard_block: return "UNKNOWN"
        try:
            if pyperclip.paste()==event.content:
                pyperclip.copy("")
                return "APPLIED"
            return "UNKNOWN"
        except Exception:
            logger.exception("Clipboard mitigation failed")
            return "FAILED"
    if event.channel=="USB":
        if not enforce_usb_removal: return "UNKNOWN"
        path_value=event.metadata.get("source_path")
        expected_size=event.metadata.get("file_size_bytes")
        expected_mtime=event.metadata.get("file_mtime_ns")
        if not path_value or expected_size is None or expected_mtime is None:
            return "UNKNOWN"
        path=Path(path_value)
        try:
            if not is_removable_path(path) or path.is_dir() or path.is_symlink():
                return "FAILED"
            current=path.stat()
            if current.st_size!=expected_size or current.st_mtime_ns!=expected_mtime:
                return "UNKNOWN"
            path.unlink()
            return "APPLIED"
        except OSError:
            logger.exception("Could not remove blocked file from removable drive")
            return "FAILED"
    return "UNKNOWN"
