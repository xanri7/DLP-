"""Best-effort Windows removable-drive monitor; does not prevent file writes."""
import ctypes
import os
import string
import uuid
from datetime import datetime,timezone
from pathlib import Path
from common.contracts import ChannelEvent

TEXT_EXTENSIONS={".txt",".csv",".log",".json",".xml",".html",".htm",".md"}
SKIP={"$recycle.bin","system volume information"}

def removable_drives():
    if os.name!="nt": return []
    kernel32 = ctypes.windll.kernel32
    kernel32.GetDriveTypeW.argtypes = [ctypes.c_wchar_p]
    kernel32.GetDriveTypeW.restype = ctypes.c_uint
    return [letter+":\\" for letter in string.ascii_uppercase
            if kernel32.GetDriveTypeW(letter+":\\")==2]

def _content(path,limit):
    try:
        if path.suffix.lower() not in TEXT_EXTENSIONS or path.stat().st_size>limit: return ""
        return path.read_text(encoding="utf-8",errors="ignore")
    except OSError: return ""

def monitor_usb(stop_event, interval=3.0, max_file_bytes=2*1024*1024):
    seen={}
    while not stop_event.is_set():
        for drive in removable_drives():
            for root,dirs,names in os.walk(drive):
                dirs[:]=[d for d in dirs if d.lower() not in SKIP]
                for name in names:
                    path=Path(root)/name
                    try:
                        stat=path.stat(); key=str(path).lower()
                        signature=(stat.st_size,stat.st_mtime_ns)
                        if seen.get(key)==signature: continue
                        seen[key]=signature
                        content=_content(path,max_file_bytes)
                        yield ChannelEvent(event_id=str(uuid.uuid4()),channel="USB",event_type="FILE_WRITE",
                            timestamp=datetime.now(timezone.utc).isoformat(),
                            content_type="TEXT" if content else "FILE_METADATA",
                            content_length=len(content) if content else stat.st_size,content=content,
                            metadata={"file_extension":path.suffix.lower().lstrip("."),"file_size":stat.st_size})
                    except OSError: continue
        stop_event.wait(interval)
