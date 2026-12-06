# NEON SENTINEL DLP Demo Guide

This guide demonstrates the Agent-led enforcement architecture.

## Architecture shown in the demo

- The Server is the policy authority: administrators create and manage policies and rules.
- The Agent downloads a versioned policy bundle and stores a validated local cache.
- The Agent performs detection, evaluates the cached rules, and applies endpoint actions locally.
- The Server receives metadata-only event reports and records decisions and enforcement results.
- If the Server is unreachable, the Agent keeps enforcing from its last valid policy cache and queues metadata-only event reports for later synchronization.

The Server does not make or override the endpoint enforcement decision.

## 1. Prepare the Windows demo machine

Use Windows 10/11. Open PowerShell in the repository folder.

Install dependencies:

```powershell
py -m pip install -r requirements.txt
```

## 2. Start the Server

In PowerShell window 1, run:

```powershell
py run.py
```

This single command initializes/migrates the database, creates the default demo administrator if needed, seeds the default sensitive-data types and **Real-World Protection** policy/rules if they do not already exist, and starts the API/dashboard. You no longer need separate database initialization, rule seeding, or API startup commands.

Because the Agent is on another machine, bind the Server to the LAN interface:

```powershell
$env:NEON_HOST = "0.0.0.0"
py run.py
```

Allow inbound TCP port `5000` through Windows Firewall on the trusted lab network. The Agent must use this Server machine's LAN IP.

Open http://127.0.0.1:5000 in your browser and sign in with the automatically created demo administrator:

- Username: `xan`
- Password: `1111`

Change this password immediately from **Account**. This weak default is for the isolated project demo only. Do not expose the Server to an untrusted network while it is active.

## 3. Register the Agent device

1. Open **Devices** in the dashboard.
2. Register the Windows demo computer with a device ID such as `demo-pc`.
3. Issue a device token for that device.
4. Copy the token immediately and keep it private. It is displayed only once.
5. Open **Policies**.
6. Find **Real-World Protection** and switch its mode from `MONITOR` to `ENFORCE`.
7. Confirm that the policy is enabled.

Important: `MONITOR` records a BLOCK decision but does not apply endpoint blocking. The demo must use `ENFORCE` to demonstrate blocking.

## 4. Configure and start the Agent on the endpoint machine

Copy only the repository's `agent/` folder to the separate Windows endpoint. The endpoint does not need root `run.py`, the Server source code, Flask, or the Server database.

From the directory containing the copied `agent` folder, install the Agent-only dependency and start it:

```powershell
py -m pip install -r agent\requirements.txt
py -m agent
```

On first launch, enter the Server machine's LAN URL (for example, `http://192.168.1.10:5000`), the Device ID, and the device token issued in the Server dashboard. Do not enter `127.0.0.1`: that would point to the endpoint itself. The Agent saves its settings under `%USERPROFILE%\.neon_sentinel\agent_config.json`.

For an isolated lab LAN, confirm the HTTP warning when prompted. Use HTTPS outside the isolated lab. Later launches require only:

```powershell
py -m agent
```

Watch the Agent log. It should start, contact the Server, and download the current policy bundle. The cache is stored under:

```text
%USERPROFILE%\.neon_sentinel\policy.json
```

The pending metadata event queue is stored under:

```text
%USERPROFILE%\.neon_sentinel\pending_events.json
```

Keep the Agent running during the following tests.

## 5. Demo A — clipboard BLOCK

In a third PowerShell window, put a fake test AWS access key into the clipboard:

```powershell
Set-Clipboard "AKIAIOSFODNN7EXAMPLE"
```

Expected result:

1. The Agent detects the clipboard change.
2. Local detection identifies `AWS_ACCESS_KEY`.
3. The cached policy matches **Block AWS keys**.
4. The Agent decides `BLOCK` locally.
5. The Agent clears the clipboard if it still contains the exact captured value.
6. The Agent reports the decision and enforcement status to the Server.
7. The dashboard records the event.

The key above is a fake test string; do not use real credentials in a demo.

## 6. Demo B — clipboard ALERT

Run:

```powershell
Set-Clipboard "password=DemoOnly12345"
```

Expected result:

- The Agent detects `PASSWORD_ASSIGNMENT`.
- The matching rule returns `ALERT`.
- The clipboard is not cleared because the rule is ALERT, not BLOCK.
- The event appears in the Server dashboard.

You can also demonstrate the Iraqi phone or IBAN alert patterns using synthetic test values only.

## 7. Demo C — USB BLOCK

1. Insert a USB flash drive.
2. Confirm its drive letter in File Explorer (for example, `E:`).
3. Create a new test file on that USB after the Agent has started:

```powershell
Set-Content "E:\DLP-demo-private-key.txt" "-----BEGIN PRIVATE KEY-----"
```

Replace `E:` with the actual USB drive letter.

Expected result:

1. The Agent discovers the new file on the removable drive.
2. It scans the supported text content locally.
3. It detects `PRIVATE_KEY`.
4. The cached policy returns `BLOCK`.
5. The Agent verifies the file is still the same file on a Windows removable drive, then removes it.
6. The event and final enforcement status appear in the dashboard.

Use a normal USB flash drive. Some external SSDs/HDDs are classified by Windows as fixed drives and are not detected by the current removable-drive monitor.

## 8. Demo D — prove offline enforcement

This is the most important architecture demonstration.

1. First confirm that the Agent downloaded the policy and that the policy cache exists.
2. Stop the Server process in PowerShell window 1 with Ctrl+C. **Do not stop the Agent.**
3. In window 3, run:

```powershell
Set-Clipboard "AKIAIOSFODNN7EXAMPLE"
```

4. Observe the Agent log: it should still detect the AWS key, decide `BLOCK`, and clear the clipboard using its cached policy.
5. Confirm that the pending event queue file now contains queued metadata. It must not contain the raw clipboard value.
6. Restart the Server with the same one-command startup:

```powershell
py run.py
```

7. Wait for the next policy refresh/heartbeat cycle (default: 60 seconds), or generate another test event to trigger a queue flush.
8. Refresh the dashboard. The offline event should synchronize, including the local decision and final enforcement status.

What this proves: the endpoint's protection does not depend on a live Server connection. Only policy updates and central event reporting require connectivity.

## 9. What to explain while presenting

- Policies are created and controlled centrally on the Server.
- The Agent receives a versioned policy bundle and caches it locally.
- Sensitive content is scanned and evaluated on the endpoint; raw clipboard/file content is not sent to the Server.
- The Agent is the enforcement decision-maker. The Server stores the Agent's decision and the final enforcement result for auditing.
- When disconnected, the Agent keeps using the last valid cached policy and queues metadata-only reports for synchronization after reconnection.

## 10. Honest prototype limitations

- Clipboard protection is a polling-based post-copy mitigation. Another process could read clipboard data before the Agent clears it.
- USB protection is polling-based post-copy removal, not a filesystem minifilter or true pre-write block.
- Content scanning currently supports common text files and OpenXML Office formats; other formats may be metadata-only.
- Only drives Windows reports as removable are monitored; some external SSDs/HDDs appear as fixed drives.
- The demo should be tested on the actual Windows machine and USB hardware. CI tests do not replace Windows endpoint testing.
- If the Agent has never downloaded a valid policy, it has no cached rules to enforce. It reports an ALERT decision without destructive enforcement until a valid policy is available.
