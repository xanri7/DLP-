"""Client for the Server branch's authenticated Agent gateway."""
import json
import urllib.error
import urllib.request

class AgentClient:
    def __init__(self,base_url,token,timeout=8):
        self.base_url=base_url.rstrip("/")
        self.token=token
        self.timeout=timeout

    def _request(self,method,path,payload=None,extra_headers=None):
        body=None if payload is None else json.dumps(payload,separators=(",",":")).encode("utf-8")
        headers={"Accept":"application/json","Authorization":"Bearer "+self.token}
        if body is not None: headers["Content-Type"]="application/json"
        if extra_headers: headers.update(extra_headers)
        request=urllib.request.Request(self.base_url+path,data=body,headers=headers,method=method)
        try:
            with urllib.request.urlopen(request,timeout=self.timeout) as response:
                raw=response.read(1024*1024+1)
                if len(raw)>1024*1024: raise RuntimeError("Server response exceeded 1 MiB")
                return (json.loads(raw.decode("utf-8")) if raw else {}),response.headers
        except urllib.error.HTTPError as exc:
            if exc.code==304:
                return None,exc.headers
            detail=exc.read(2048).decode("utf-8",errors="replace")
            raise RuntimeError("Server returned HTTP %s: %s"%(exc.code,detail)) from exc
        except (urllib.error.URLError,TimeoutError,OSError) as exc:
            raise RuntimeError("Server unavailable: %s"%exc) from exc

    @staticmethod
    def _data(response):
        if not isinstance(response,dict):
            raise RuntimeError("Invalid Server response")
        if "error" in response:
            error=response["error"]
            raise RuntimeError("Server error: %s"%(error.get("message","unknown error") if isinstance(error,dict) else error))
        return response.get("data",response)

    def heartbeat(self):
        response,_=self._request("POST","/api/v1/agent/heartbeat",{})
        return self._data(response)

    def fetch_policy(self,etag=None):
        headers={"If-None-Match":'"'+etag.strip('"')+'"'} if etag else None
        response,response_headers=self._request("GET","/api/v1/agent/policy",extra_headers=headers)
        if response is None:
            return None
        return self._data(response)

    def report_event(self,report):
        response,_=self._request("POST","/api/v1/agent/events",report)
        return self._data(response)

    def report_enforcement(self,event_id,status):
        response,_=self._request("PATCH","/api/v1/agent/events/"+event_id+"/enforcement",
                                 {"enforcement_status":status})
        return self._data(response)
