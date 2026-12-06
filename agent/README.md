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

On first launch, enter:
1. The Server machine's LAN URL, for example `http://192.168.1.10:5000` (do not use `127.0.0.1`).
2. The Device ID registered in the Server dashboard.
3. The device API token issued by the Server dashboard.

The Agent saves these settings under `%USERPROFILE%\\.neon_sentinel\\agent_config.json`. Later launches need only **Run** in PyCharm or `py -m agent`.

For HTTP, explicitly confirm that the connection is on an isolated, trusted lab LAN. Use HTTPS outside that environment. Keep the device token private.

## Server-side preparation

On the Server machine, register the endpoint under **Devices** and issue its token before starting the Agent. Make sure the Server is reachable from the endpoint over the LAN and that the firewall allows the Server's configured port.
