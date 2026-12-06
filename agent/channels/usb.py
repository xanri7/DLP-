"""Windows removable-drive polling and bounded local text inspection."""
import ctypes
import os
import string
import time
import uuid
import zipfile
from datetime import datetime,timezone
from pathlib import Path
from xml.etree import ElementTree
if __package__ == "agent.channels":
    from ..contracts import ChannelEvent
else:
    from contracts import ChannelEvent

TEXT_EXTENSIONS={".txt",".csv",".log",".json",".xml",".html",".htm",".md",".ini",".yaml",".yml",".sql",".py",".js",".ps1",".bat"}
OPENXML_EXTENSIONS={".docx",".xlsx",".pptx"}
SKIP_DIRS={"$recycle.bin","system volume information"}

def removable_drives():
    if os.name!="nt": return []
    kernel32=ctypes.windll.kernel32
    kernel32.GetDriveTypeW.argtypes=[ctypes.c_wchar_p]
    kernel32.GetDriveTypeW.restype=ctypes.c_uint
    return [letter+":\\" for letter in string.ascii_uppercase
            if kernel32.GetDriveTypeW(letter+":\\")==2]

def _read_content(path,max_bytes):
    try:
        size=path.stat().st_size
        if size>max_bytes: return ""
        suffix=path.suffix.lower()
        if suffix in TEXT_EXTENSIONS:
            return path.read_text(encoding="utf-8",errors="ignore")
        if suffix in OPENXML_EXTENSIONS:
            chunks=[]; total=0
            with zipfile.ZipFile(path) as archive:
                for member in archive.infolist():
                    if not member.filename.endswith(".xml"): continue
                    total+=member.file_size
                    if total>max_bytes*4: return ""
                    try:
                        root=ElementTree.fromstring(archive.read(member))
                        chunks.extend(node.text for node in root.iter() if node.text)
                    except (ElementTree.ParseError,KeyError,RuntimeError):
                        continue
            return "\n".join(chunks)[:max_bytes*4]
    except (OSError,zipfile.BadZipFile,PermissionError):
        return ""
    return ""

def monitor_usb(stop_event,interval=2.0,max_file_bytes=2*1024*1024):
    seen={}
    agent_started_ns=time.time_ns()
    while not stop_event.is_set():
        for drive in removable_drives():
            for root,dirs,names in os.walk(drive):
                dirs[:]=[d for d in dirs if d.lower() not in SKIP_DIRS]
                for name in names:
                    path=Path(root)/name
                    try:
                        stat=path.stat()
                        signature=(stat.st_size,stat.st_mtime_ns)
                        key=str(path).lower()
                        if seen.get(key)==signature: continue
                        is_first_observation=key not in seen
                        seen[key]=signature
                        # Do not retroactively delete files that were already on the USB before Agent startup.
                        if is_first_observation and getattr(stat,"st_ctime_ns",0)<agent_started_ns:
                            continue
                        content=_read_content(path,max_file_bytes)
                        yield ChannelEvent(
                            event_id=str(uuid.uuid4()),channel="USB",event_type="FILE_WRITE",
                            timestamp=datetime.now(timezone.utc).isoformat(),
                            content_type="TEXT" if content else "FILE_METADATA",
                            content_length=stat.st_size,content=content,
                            metadata={"file_extension":path.suffix.lower().lstrip("."),
                                "file_size":stat.st_size,"source_path":str(path),
                                "file_size_bytes":stat.st_size,"file_mtime_ns":stat.st_mtime_ns})
                    except OSError:
                        continue
        if len(seen)>50000: seen.clear()
        stop_event.wait(interval)
