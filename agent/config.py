"""Environment-backed configuration and first-run setup for the standalone Agent."""
import json
import os
from dataclasses import dataclass
from pathlib import Path


def _bool(name, default):
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class AgentConfig:
    server_url: str = os.getenv("DLP_SERVER_URL", "").rstrip("/")
    device_id: str = os.getenv("DLP_DEVICE_ID", "")
    api_token: str = os.getenv("DLP_API_TOKEN", "")
    poll_interval: float = float(os.getenv("DLP_POLICY_POLL_SECONDS", "60"))
    clipboard_interval: float = float(os.getenv("DLP_CLIPBOARD_POLL_SECONDS", "0.25"))
    usb_interval: float = float(os.getenv("DLP_USB_POLL_SECONDS", "2"))
    enable_clipboard: bool = _bool("DLP_ENABLE_CLIPBOARD", True)
    enable_usb: bool = _bool("DLP_ENABLE_USB", True)
    enforce_clipboard_block: bool = _bool("DLP_ENFORCE_CLIPBOARD_BLOCK", True)
    enforce_usb_removal: bool = _bool("DLP_ENFORCE_USB_REMOVAL", True)
    allow_insecure_http: bool = _bool("DLP_ALLOW_INSECURE_HTTP", False)
    state_dir: Path = Path(os.getenv("DLP_STATE_DIR", str(Path.home() / ".neon_sentinel")))
    max_file_bytes: int = int(os.getenv("DLP_MAX_FILE_BYTES", str(2 * 1024 * 1024)))

    def validate(self):
        if self.poll_interval < 5 or self.clipboard_interval < 0.1 or self.usb_interval < 0.5:
            raise ValueError("Polling interval below safe minimum")
        if self.max_file_bytes < 1024:
            raise ValueError("DLP_MAX_FILE_BYTES must be at least 1024")
        if not self.server_url or not self.api_token or not self.device_id:
            raise ValueError("Server URL, Device ID, and API token are required")
        normalized_url = self.server_url.strip().lower()
        if not normalized_url.startswith("https://"):
            local = normalized_url.startswith(("http://127.0.0.1", "http://localhost"))
            if not local and not self.allow_insecure_http:
                raise ValueError("HTTP is disabled unless explicitly allowed for an isolated lab network")
        self.state_dir.mkdir(parents=True, exist_ok=True)
        return self


def load_agent_config():
    """Load saved settings, or interactively configure the Agent once."""
    default = AgentConfig()
    config_path = default.state_dir / "agent_config.json"
    saved = {}
    try:
        saved = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(saved, dict):
            saved = {}
    except (FileNotFoundError, OSError, ValueError):
        saved = {}

    # Explicit environment variables take precedence over the saved configuration.
    values = {
        "server_url": os.getenv("DLP_SERVER_URL", saved.get("server_url", default.server_url)).strip().rstrip("/"),
        "device_id": os.getenv("DLP_DEVICE_ID", saved.get("device_id", default.device_id)),
        "api_token": os.getenv("DLP_API_TOKEN", saved.get("api_token", default.api_token)),
        "allow_insecure_http": _bool("DLP_ALLOW_INSECURE_HTTP", saved.get("allow_insecure_http", default.allow_insecure_http)),
    }

    if not all(values[k] for k in ("server_url", "device_id", "api_token")):
        print("\nNEON SENTINEL Agent — first-time setup")
        print("Enter the Server machine's LAN address, not 127.0.0.1.")
        if not values["server_url"]:
            values["server_url"] = input("Server URL (example: http://192.168.1.10:5000): ").strip().rstrip("/")
        if not values["device_id"]:
            values["device_id"] = input("Device ID (from Server dashboard): ").strip()
        if not values["api_token"]:
            # Use standard input so IDE Run consoles can reliably read the token.
            # Note: input() displays the token while it is being typed.
            values["api_token"] = input("Device API token (from Server dashboard; visible while typing): ").strip()
    # Ask for HTTP consent even when the other settings were loaded from disk.
    # Otherwise a previously saved configuration with allow_insecure_http=False
    # skips setup and fails validation without giving the user a chance to approve.
    normalized_url = values["server_url"].strip().lower()
    is_local_http = normalized_url.startswith(("http://127.0.0.1", "http://localhost"))
    if normalized_url.startswith("http://") and not is_local_http and not values["allow_insecure_http"]:
        answer = input(
            "This uses HTTP. Is this a trusted isolated lab network or private VPN? [y/N]: "
        ).strip().lower()
        values["allow_insecure_http"] = answer in {"y", "yes"}

    print("DEBUG server_url:", repr(values["server_url"]))
    print("DEBUG allow_insecure_http:", repr(values["allow_insecure_http"]))
    print("DEBUG env override:", repr(os.getenv("DLP_ALLOW_INSECURE_HTTP")))
    print("DEBUG config_path:", str(config_path))

    config = AgentConfig(
        server_url=values["server_url"],
        device_id=values["device_id"],
        api_token=values["api_token"],
        allow_insecure_http=values["allow_insecure_http"],
    ).validate()

    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(values, indent=2), encoding="utf-8")
    try:
        os.chmod(config_path, 0o600)
    except OSError:
        pass
    print("Agent settings saved locally. You won't need to enter them again.")
    return config
