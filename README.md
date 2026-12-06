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

The Server listens on `http://127.0.0.1:5000` by default. For a separate Agent machine, start it with LAN binding from PowerShell:

```powershell
$env:NEON_HOST = "0.0.0.0"
python run.py
```

Allow inbound TCP port `5000` through the Server machine's firewall on the trusted lab network. The root `run.py` is Server-only; it does not start the endpoint Agent.

On first startup, the Server automatically creates the demo administrator:

- Username: `xan`
- Password: `1111`

Sign in at the dashboard, then change this default password immediately from **Account**. This weak password is for the isolated project demo only; do not expose the Server to an untrusted network while it is active.

After signing in, register a device and issue its bearer token. On the Policies page, switch **Real-World Protection** from `MONITOR` to `ENFORCE` if you want its BLOCK rules to trigger endpoint mitigation. MONITOR records decisions without enforcing them.

### Deploy the Windows Agent on a separate machine

The endpoint machine needs **only the `agent/` folder**. Copy that folder from this repository to the Windows endpoint; do not copy the Server, root `run.py`, or database.

From the directory containing the copied `agent` folder:

```powershell
py -m pip install -r agent\requirements.txt
py -m agent
```

On its first launch, the Agent asks for the Server's LAN URL, Device ID, and device API token. It saves these locally under `%USERPROFILE%\.neon_sentinel\agent_config.json`. Every later launch is just `py -m agent`.

Use the Server machine's LAN IP (for example, `http://192.168.1.10:5000`), **not** `127.0.0.1`. HTTP requires explicit confirmation for an isolated lab LAN; use HTTPS outside that environment. Register the device and issue its token in the Server dashboard first.

For database initialization without starting the Server, use `python run.py init-db`.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m unittest discover -s server/tests_new -v
```

See [DEMO_GUIDE.md](DEMO_GUIDE.md) for the detailed end-to-end demo, including clipboard/USB tests and offline enforcement. See [AGENT.md](AGENT.md) for Agent configuration, endpoint behavior, and enforcement limitations.
