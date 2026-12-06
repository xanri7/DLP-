# NEON SENTINEL Endpoint Agent

This folder is the complete endpoint-side application. Copy **only this `agent` folder** to the Windows endpoint machine. The endpoint does not need the Server source code, the root `run.py`, Flask, or the Server database.

## Install

From the directory that contains the copied `agent` folder:

```powershell
py -m pip install -r agent\requirements.txt
```

## Start from PyCharm

Open `agent/main.py` and click **Run**. If PyCharm asks for a working directory, set it to the `agent` folder itself. The imports support direct script execution as well as package execution.

You can also start it from the directory containing `agent`:

```powershell
py -m agent
```

## Change the Server address

Every time the Agent starts, it asks:

```text
Server IP or URL [current-address] (Enter to keep):
```

- Type only the Server IP, e.g. `192.168.68.114` — the Agent adds `http://` and port `5000`.
- Or enter a full address, e.g. `http://192.168.68.114:5000`.
- Press **Enter** to keep the current address.

The new address is saved automatically in `%USERPROFILE%\.neon_sentinel\agent_config.json`. Your Device ID and API token are kept, so changing networks does not require registering the device again.

On first launch, also enter the Device ID and API token registered in the Server dashboard.

For HTTP, explicitly confirm that the connection is on an isolated, trusted lab LAN or private VPN. Use HTTPS outside that environment. Keep the device token private.

## Server-side preparation

On the Server machine, register the endpoint under **Devices** and issue its token before starting the Agent. Make sure the Server is reachable from the endpoint over the LAN and that the firewall allows the Server's configured port.
