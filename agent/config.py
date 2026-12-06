import os
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class AgentConfig:
    server_url: str = os.getenv("DLP_SERVER_URL", "").rstrip("/")
    device_id: str = os.getenv("DLP_DEVICE_ID", "")
    policy_id: str = os.getenv("DLP_POLICY_ID", "")
    api_token: str = os.getenv("DLP_API_TOKEN", "")
    poll_interval: float = float(os.getenv("DLP_POLICY_POLL_SECONDS", "60"))
    clipboard_interval: float = float(os.getenv("DLP_CLIPBOARD_POLL_SECONDS", "1"))
    usb_interval: float = float(os.getenv("DLP_USB_POLL_SECONDS", "3"))
    enable_clipboard: bool = os.getenv("DLP_ENABLE_CLIPBOARD", "true").lower() in ("1","true","yes")
    enable_usb: bool = os.getenv("DLP_ENABLE_USB", "true").lower() in ("1","true","yes")
    enforce_clipboard_block: bool = os.getenv("DLP_ENFORCE_CLIPBOARD_BLOCK", "false").lower() in ("1","true","yes")
    state_dir: Path = Path(os.getenv("DLP_STATE_DIR", str(Path.home()/".neon_sentinel")))
    max_file_bytes: int = int(os.getenv("DLP_MAX_FILE_BYTES", str(2*1024*1024)))

    def validate(self):
        if self.poll_interval < 5 or self.clipboard_interval < .2 or self.usb_interval < 1:
            raise ValueError("Polling interval below safe minimum")
        if self.max_file_bytes < 1024:
            raise ValueError("Maximum file size must be at least 1024 bytes")
        if self.server_url and not (self.server_url.startswith("https://") or self.server_url.startswith("http://127.0.0.1")):
            raise ValueError("Server URL must use HTTPS except localhost")
        self.state_dir.mkdir(parents=True, exist_ok=True)
        return self
