"""Wire-level smoke test against the public MCP process (requires optional SDK)."""
import importlib.util
import json
import os
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request


@unittest.skipUnless(importlib.util.find_spec("mcp"), "optional MCP SDK not installed")
class MCPProtocolTests(unittest.TestCase):
    def test_public_tools_and_isolation(self):
        env = {**os.environ, "MCP_ALLOWED_HOSTS":"127.0.0.1:8001",
               "MCP_ALLOWED_ORIGINS":"http://127.0.0.1:8001"}
        process = subprocess.Popen([sys.executable,"public_mcp.py"],env=env,
                                   stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.addCleanup(process.wait, 10)
        self.addCleanup(process.terminate)
        url="http://127.0.0.1:8001/mcp"
        headers={"Content-Type":"application/json","Accept":"application/json, text/event-stream"}
        def call(method, params, request_id):
            data={"jsonrpc":"2.0","method":method,"params":params,"id":request_id}
            with urllib.request.urlopen(urllib.request.Request(url,
                   data=json.dumps(data).encode(),headers=headers),timeout=5) as response:
                return json.load(response)
        for _ in range(50):
            if process.poll() is not None:
                self.fail("MCP server exited")
            try:
                hello=call("initialize",{"protocolVersion":"2025-11-25","capabilities":{},
                     "clientInfo":{"name":"agenthub-test","version":"1"}},1)
                break
            except urllib.error.URLError:
                time.sleep(.2)
        else:
            self.fail("MCP initialization unavailable")
        self.assertIn("result",hello)
        headers["MCP-Protocol-Version"]=hello["result"]["protocolVersion"]
        notice={"jsonrpc":"2.0","method":"notifications/initialized"}
        with urllib.request.urlopen(urllib.request.Request(url,
             data=json.dumps(notice).encode(),headers=headers),timeout=5) as response:
            self.assertEqual(response.status,202)
        tools=call("tools/list",{},2)["result"]["tools"]
        self.assertEqual({t["name"] for t in tools},{"assess_agent_action","run_policy_benchmark"})
        self.assertTrue(all(t["annotations"]["readOnlyHint"] for t in tools))
        result=call("tools/call",{"name":"assess_agent_action","arguments":{
            "tool":"example.publish","action":"publish","policy":"allow","external":True}},3)
        self.assertFalse(result["result"].get("isError",False))
        self.assertIn("review_required",json.dumps(result))
        blocked=call("tools/call",{"name":"execute_transfer","arguments":{}},4)
        self.assertTrue("error" in blocked or blocked["result"].get("isError",False))
        with self.assertRaises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen("http://127.0.0.1:8001/api/control/metrics",timeout=5)
        self.assertEqual(exc.exception.code,404)
