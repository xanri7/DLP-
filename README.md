# NEON SENTINEL DLP

A Python DLP prototype with a central policy-management Server and Windows endpoint Agent.

## Architecture
- **Server:** is the policy authority. It owns administrators, devices, sensitive-data types, policies, rules, incidents, and audit records, and distributes versioned policy bundles to Agents.
- **Agent:** is the enforcement decision-maker. It monitors clipboard and removable-drive activity, scans content locally using Server-defined patterns, evaluates its last valid policy cache, and applies endpoint actions locally.
- **Offline behavior:** if the Server becomes unavailable, the Agent continues enforcing from its cached policy and durably queues metadata-only event reports. Queued reports and enforcement statuses synchronize after reconnection. Raw content remains on the endpoint.
- **Audit flow:** the Server records the Agent's local decision and final enforcement status; it does not override endpoint enforcement decisions.

## Setup
Python 3.10+:
```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py init-db
python -m server.real_world_rules
python -m server.api_routes
```
The Server starts on `127.0.0.1:5000`. Create the first admin once with:
```powershell
$body = @{ username = "admin"; password = "REPLACE_WITH_A_LONG_UNIQUE_PASSWORD" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5000/api/v1/auth/setup" -ContentType "application/json" -Body $body
```
Open `http://127.0.0.1:5000`, log in, register a device, and issue its bearer token. On the Policies page, switch `Real-World Protection` from `MONITOR` to `ENFORCE` if you want its BLOCK rules to trigger endpoint mitigation. MONITOR records decisions without enforcing them.

Configure the Windows Agent in a second terminal:
```powershell
$env:DLP_SERVER_URL="http://127.0.0.1:5000"
$env:DLP_DEVICE_ID="YOUR_DEVICE_ID"
$env:DLP_API_TOKEN="YOUR_DEVICE_TOKEN"
python -m agent.main
```

For isolated lab machines, configure `NEON_HOST=0.0.0.0` on the Server and explicitly set `DLP_ALLOW_INSECURE_HTTP=true` on the Agent if using HTTP. Do not expose the Flask development server over the public Internet.

## Tests
```powershell
python -m unittest discover -s tests -v
python -m unittest discover -s server/tests_new -v
```

See [DEMO_GUIDE.md](DEMO_GUIDE.md) for the detailed end-to-end demo, including clipboard/USB tests and offline enforcement. See [AGENT.md](AGENT.md) for Agent configuration, endpoint behavior, and enforcement limitations.
