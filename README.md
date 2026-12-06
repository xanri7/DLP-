# NEON SENTINEL DLP — Phase 1

Python 3.10+. The Server core uses the standard library; the Agent requires pyperclip for clipboard access.

## Server core
Initialize the database: `python run.py init-db`
Run core tests: `python -m unittest discover -s tests -v`

The Server currently implements database, policies, rules, metadata policy evaluation, device inventory, incidents, administrator authentication primitives, and audit logs. HTTP routes and the browser dashboard are not implemented.

## Endpoint Agent prototype
See [AGENT.md](AGENT.md) for Windows setup, configuration, capabilities, and limitations.

Run on Windows in the logged-in desktop user's session:
`python -m agent.main`

Agent tests:
`python -m unittest tests.test_agent -v`

The Agent monitors clipboard changes and removable-drive file changes, performs local pattern detection, caches policies, and prepares metadata-only event reports. The Agent HTTP client defines the integration contract, but remote policy/event endpoints are not available until Server API routes are implemented.

## Important prototype limitations
- Clipboard blocking is best-effort post-detection mitigation, not guaranteed prevention.
- USB polling detects files after they are written; it cannot prevent the write.
- Reliable endpoint enforcement requires OS-level integration and Windows testing.
- Raw clipboard/file content is processed locally and is not included in Agent event reports.
