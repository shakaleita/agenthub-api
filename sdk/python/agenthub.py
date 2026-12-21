"""Minimal private control plane client; only standard library required."""
import json
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class AgentHub:
    def __init__(self, base_url="http://127.0.0.1:8000", api_token=""):
        self.base = base_url.rstrip("/")
        self.token = api_token

    def _call(self, path, payload=None, agent_token=""):
        headers = {"X-API-Token": self.token, "Content-Type": "application/json"}
        if agent_token:
            headers["X-Agent-Token"] = agent_token
        req = urllib.request.Request(self.base + "/api/control/" + path,
                    data=None if payload is None else json.dumps(payload).encode(), headers=headers)
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=30) as response:
            return json.load(response)

    def simulate(self, **scenario):
        return self._call("simulate", scenario)

    def benchmark(self):
        return self._call("benchmark")

    def run(self, agent_token, **request):
        return self._call("models/run", request, agent_token)
