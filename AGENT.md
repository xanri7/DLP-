# NEON SENTINEL Endpoint Agent

## Implemented prototype features
- Clipboard polling and local sensitive-data detection.
- Windows removable-drive polling for newly created or modified files.
- Local, persistent policy cache with schema validation and rollback rejection.
- Metadata-only event reporting client and background policy refresh contract.
- Optional best-effort clipboard clearing for BLOCK decisions.
- Structured logging, bounded event queue, and graceful shutdown.

## Critical enforcement limitation
This is a user-mode prototype, not a kernel-level DLP product. Clipboard clearing happens after detection and is best-effort; it is not guaranteed prevention. USB monitoring sees a file after it is written and cannot block the write. Reliable USB prevention needs Windows endpoint controls or a signed filesystem minifilter. Do not claim the current polling monitor prevents USB exfiltration.

## Windows setup
Create a Python 3.10+ virtual environment, install requirements.txt, then run:
- python -m agent.main

Run in the logged-in desktop user's session so clipboard access works. USB monitoring is Windows-only.

## Environment configuration
- DLP_SERVER_URL: optional HTTPS Server URL (HTTP allowed only for 127.0.0.1).
- DLP_API_TOKEN: optional bearer token.
- DLP_DEVICE_ID and DLP_POLICY_ID: identifiers for remote policy polling.
- DLP_POLICY_POLL_SECONDS: default 60, minimum 5.
- DLP_CLIPBOARD_POLL_SECONDS: default 1, minimum 0.2.
- DLP_USB_POLL_SECONDS: default 3, minimum 1.
- DLP_ENABLE_CLIPBOARD and DLP_ENABLE_USB: default true.
- DLP_ENFORCE_CLIPBOARD_BLOCK: default false; enables best-effort clipboard clearing.
- DLP_STATE_DIR: default user home directory under .neon_sentinel.
- DLP_MAX_FILE_BYTES: default 2 MiB maximum inspected text file size.

## Server integration status
The current Server phase has no HTTP routes. Remote mode expects GET /api/agent/devices/{device_id}/policies/{policy_id} returning policy_id, version, mode, default_action, and rules; and POST /api/agent/events accepting the metadata-only event object. These routes and device authentication must be implemented server-side before remote mode can work. Until then the Agent uses its local policy cache or MONITOR/ALERT fallback.

## Tests
Run: python -m unittest tests.test_agent -v
