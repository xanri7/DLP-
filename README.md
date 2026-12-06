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
```

### Start the Server

From the repository root:

```powershell
python run.py
```

This single command:
1. Initializes or migrates the database.
2. Seeds the default sensitive-data types and the **Real-World Protection** policy/rules (without duplicating existing entries).
3. Starts the Flask API and dashboard.

The Server listens on `http://127.0.0.1:5000` by default. You can also use `python run.py server`.

On first setup, create the administrator account once. In a second PowerShell window, run:

```powershell
$body = @{ username = "admin"; password = "REPLACE_WITH_A_LONG_UNIQUE_PASSWORD" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5000/api/v1/auth/setup" -ContentType "application/json" -Body $body
```

Open the dashboard, log in, register a device, and issue its bearer token. On the Policies page, switch **Real-World Protection** from `MONITOR` to `ENFORCE` if you want its BLOCK rules to trigger endpoint mitigation. MONITOR records decisions without enforcing them.

### Start the Windows Agent

Configure the Agent in a second PowerShell window:

```powershell
$env:DLP_SERVER_URL = "http://127.0.0.1:5000"
$env:DLP_DEVICE_ID = "YOUR_DEVICE_ID"
$env:DLP_API_TOKEN = "YOUR_DEVICE_TOKEN"
python run.py agent
```

The Agent entry point is `agent/main.py`; `python -m agent.main` remains supported as an equivalent direct start command. The unified launcher uses the same Agent configuration and startup flow.

For isolated lab machines, configure `NEON_HOST=0.0.0.0` on the Server and explicitly set `DLP_ALLOW_INSECURE_HTTP=true` on the Agent if using HTTP. Do not expose the Flask development server over the public Internet.

For database initialization without starting the Server, use `python run.py init-db`.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m unittest discover -s server/tests_new -v
```

See [DEMO_GUIDE.md](DEMO_GUIDE.md) for the detailed end-to-end demo, including clipboard/USB tests and offline enforcement. See [AGENT.md](AGENT.md) for Agent configuration, endpoint behavior, and enforcement limitations.
