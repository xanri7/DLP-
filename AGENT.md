# NEON SENTINEL Endpoint Agent

## Architecture
The Server is the source of truth for policies, rules, and sensitive-data patterns. The Agent downloads the Server policy document from `GET /api/v1/agent/policy`, stores a local cache for offline fallback, and scans content locally using the patterns supplied by the Server. It submits metadata only to `POST /api/v1/agent/events`; the Server evaluates the active policies and returns the authoritative decision. The Agent then applies the endpoint response and reports the final status to `PATCH /api/v1/agent/events/{event_id}/enforcement`.

## Current prototype capabilities
- Clipboard polling with server-defined sensitive-data patterns.
- Windows removable-drive polling for new/modified files.
- Local inspection of common text files and OpenXML Word/Excel/PowerPoint documents.
- Server-managed policy refresh and offline cache.
- Server-side decision evaluation and incident creation.
- Best-effort clipboard clearing and removal of blocked files from removable drives.
- Metadata-only event reporting; raw clipboard/file content and local file paths are never sent to the Server.

## Windows setup
Install Python 3.10+ and dependencies:
```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Start the Server
Initialize the database and seed the built-in sensitive types and policies:
```powershell
python run.py init-db
python -m server.real_world_rules
python -m server.api_routes
```
The API listens on `127.0.0.1:5000` by default. For an isolated lab network, set `NEON_HOST=0.0.0.0` and `NEON_PORT=5000`; use a firewall and do not expose the development HTTP server to the public Internet.

On first setup, create the initial administrator once:
```powershell
$body = @{ username = "admin"; password = "REPLACE_WITH_A_LONG_UNIQUE_PASSWORD" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5000/api/v1/auth/setup" -ContentType "application/json" -Body $body
```
Open `http://127.0.0.1:5000`, sign in, register a device under Devices, and issue its device token. The token is displayed once. Keep it secret.

**Important:** seeded policies start in `MONITOR` mode. On the Policies page, switch `Real-World Protection` to `ENFORCE` to activate its BLOCK rules. In MONITOR mode the Server records BLOCK decisions but tells the Agent not to apply them.

## Configure and start the Agent
```powershell
$env:DLP_SERVER_URL="http://127.0.0.1:5000"
$env:DLP_DEVICE_ID="YOUR_DEVICE_ID"
$env:DLP_API_TOKEN="YOUR_DEVICE_TOKEN"
python -m agent.main
```
For a remote lab server using plain HTTP, explicitly set `DLP_ALLOW_INSECURE_HTTP=true` on a trusted isolated network. HTTPS is required for any non-lab deployment.

## Agent settings
- `DLP_SERVER_URL`: Server base URL.
- `DLP_DEVICE_ID`, `DLP_API_TOKEN`: device identity and bearer token issued by the admin.
- `DLP_POLICY_POLL_SECONDS`: policy refresh interval; default 60 seconds.
- `DLP_CLIPBOARD_POLL_SECONDS`: clipboard polling interval; default 0.25 seconds.
- `DLP_USB_POLL_SECONDS`: removable-drive scan interval; default 2 seconds.
- `DLP_ENABLE_CLIPBOARD`, `DLP_ENABLE_USB`: enable/disable channels; default true.
- `DLP_ENFORCE_CLIPBOARD_BLOCK`: clear matching clipboard content for enforced BLOCK decisions; default true.
- `DLP_ENFORCE_USB_REMOVAL`: remove a verified blocked file from a removable drive; default true.
- `DLP_MAX_FILE_BYTES`: maximum source file size inspected; default 2 MiB.
- `DLP_STATE_DIR`: local policy cache directory.

## Enforcement boundaries
This is a user-mode prototype. Clipboard polling and clearing are post-copy mitigations; they cannot guarantee that another application did not read the clipboard first. USB monitoring detects a file after it has appeared on the removable drive, then deletes it when the Server returns an enforced BLOCK decision. It does not intercept or prevent the underlying write at the filesystem layer. Unsupported or oversized file formats are metadata-only and can only match rules based on metadata such as file extension. Reliable pre-write prevention requires Windows endpoint controls or a signed filesystem minifilter; reliable clipboard interception requires deeper Windows integration.

## Tests
```powershell
python -m unittest tests.test_agent -v
python -m unittest discover -s server/tests_new -v
```
