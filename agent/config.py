"""Environment-backed configuration for the Windows endpoint Agent."""
import os
from dataclasses import dataclass
from pathlib import Path

def _bool(name, default):
    value=os.getenv(name)
    return default if value is None else value.strip().lower() in {"1","true","yes","on"}

@dataclass(frozen=True)
class AgentConfig:
    server_url: str=os.getenv("DLP_SERVER_URL","").rstrip("/")
    device_id: str=os.getenv("DLP_DEVICE_ID","")
    api_token: str=os.getenv("DLP_API_TOKEN","")
    poll_interval: float=float(os.getenv("DLP_POLICY_POLL_SECONDS","60"))
    clipboard_interval: float=float(os.getenv("DLP_CLIPBOARD_POLL_SECONDS","0.25"))
    usb_interval: float=float(os.getenv("DLP_USB_POLL_SECONDS","2"))
    enable_clipboard: bool=_bool("DLP_ENABLE_CLIPBOARD",True)
    enable_usb: bool=_bool("DLP_ENABLE_USB",True)
    enforce_clipboard_block: bool=_bool("DLP_ENFORCE_CLIPBOARD_BLOCK",True)
    enforce_usb_removal: bool=_bool("DLP_ENFORCE_USB_REMOVAL",True)
    allow_insecure_http: bool=_bool("DLP_ALLOW_INSECURE_HTTP",False)
    state_dir: Path=Path(os.getenv("DLP_STATE_DIR",str(Path.home()/".neon_sentinel")))
    max_file_bytes: int=int(os.getenv("DLP_MAX_FILE_BYTES",str(2*1024*1024)))

    def validate(self):
        if self.poll_interval<5 or self.clipboard_interval<0.1 or self.usb_interval<0.5:
            raise ValueError("Polling interval below safe minimum")
        if self.max_file_bytes<1024:
            raise ValueError("DLP_MAX_FILE_BYTES must be at least 1024")
        if self.server_url:
            if not self.api_token or not self.device_id:
                raise ValueError("DLP_SERVER_URL requires DLP_DEVICE_ID and DLP_API_TOKEN")
            if not self.server_url.startswith("https://"):
                local=self.server_url.startswith("http://127.0.0.1") or self.server_url.startswith("http://localhost")
                if not local and not self.allow_insecure_http:
                    raise ValueError("Use HTTPS, or explicitly set DLP_ALLOW_INSECURE_HTTP=true on an isolated lab network")
        self.state_dir.mkdir(parents=True,exist_ok=True)
        return self
