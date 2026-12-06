import json
import urllib.error
import urllib.request

class AgentClient:
    """HTTP contract for the Agent API; server routes are a separate project phase."""
    def __init__(self, base_url, token="", timeout=8):
        self.base_url, self.token, self.timeout = base_url.rstrip("/"), token, timeout

    def _request(self, method, path, payload=None):
        body = None if payload is None else json.dumps(payload).encode()
        headers = {"Accept":"application/json"}
        if body is not None: headers["Content-Type"] = "application/json"
        if self.token: headers["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(self.base_url+path, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                raw = response.read(1024*1024+1)
                if len(raw)>1024*1024: raise RuntimeError("Server response too large")
                return json.loads(raw.decode()) if raw else {}
        except urllib.error.HTTPError as exc:
            raise RuntimeError("Server HTTP %s: %s"%(exc.code,exc.read(1024).decode(errors="replace"))) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise RuntimeError("Server unavailable: %s"%exc) from exc

    def fetch_policy(self, device_id, policy_id):
        return self._request("GET","/api/agent/devices/%s/policies/%s"%(device_id,policy_id))

    def report_event(self, report):
        return self._request("POST","/api/agent/events",report)
