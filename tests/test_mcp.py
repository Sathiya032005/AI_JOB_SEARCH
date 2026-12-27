"""The MCP server, with the app faked."""
import json
import subprocess
import sys

import httpx

from jobagent import mcp_server as m


def client(seen, status=200, data=None):
    def reply(req):
        seen.append((req.method, str(req.url), req.content))
        return httpx.Response(status, json=data if data is not None else {"ok": 1})
    return httpx.Client(base_url="http://127.0.0.1:8000", transport=httpx.MockTransport(reply))


def call(c, name, **args):
    return m.handle(c, {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]


def test_tools_map_to_the_api_and_validate():
    seen = []
    c = client(seen)
    assert not call(c, "jobpilot_list_jobs", filter="a&b", remote=True).get("isError")
    assert seen[-1][:2] == ("GET", "http://127.0.0.1:8000/me/jobs?q=a%26b&remote=true&limit=20")
    call(c, "jobpilot_compare_jobs", match_ids=[1, 2])
    assert seen[-1][1].endswith("ids=1%2C2")
    call(c, "jobpilot_draft_document", kind="resume", match_id=3)
    assert seen[-1][0] == "POST" and json.loads(seen[-1][2]) == {"kind": "resume", "match_id": 3}
    n = len(seen)
    for name, args in [("jobpilot_get_job", {}), ("jobpilot_get_job", {"match_id": "../me"}), ("jobpilot_get_job", {"match_id": 1, "x": 1}),
                       ("jobpilot_draft_document", {"kind": "virus", "match_id": 1}), ("jobpilot_compare_jobs", {"match_ids": [1]}),
                       ("jobpilot_get_job", {"match_id": True})]:
        assert call(c, name, **args)["isError"]
    assert len(seen) == n  # bad input never reaches the app


def test_no_dangerous_tools():
    names = " ".join(m.TOOLS)
    assert not any(w in names for w in ("submit", "approve", "delete", "apply", "password"))
    assert all(t["method"] in ("GET", "POST") for t in m.TOOLS.values())
    assert not any(x in t["path"] for t in m.TOOLS.values() for x in ("submit", "decision", "approve", "attach"))


def test_errors_and_protocol():
    assert "new one" in call(client([], 401), "jobpilot_list_applications")["content"][0]["text"]
    assert call(client([], 404, {"detail": "Job not found"}), "jobpilot_get_job", match_id=9)["content"][0]["text"] == "Job not found"
    c = client([])
    init = m.handle(c, {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
    assert init["result"]["protocolVersion"] == "2025-03-26"
    assert m.handle(c, {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert m.handle(c, {"jsonrpc": "2.0", "id": 2, "method": "nope"})["error"]["code"] == -32601
    assert m.handle(c, [])["error"]["code"] == -32600


def test_runs_over_stdio():
    lines = '{"jsonrpc":"2.0","id":1,"method":"tools/list"}\nnot json\n'
    r = subprocess.run([sys.executable, "-m", "jobagent.mcp_server"], input=lines, capture_output=True, text=True, encoding="utf-8", timeout=60,
                       env={**__import__("os").environ, "JOBPILOT_TOKEN": "t"})
    out = [json.loads(x) for x in r.stdout.splitlines()]
    assert len(out[0]["result"]["tools"]) == len(m.TOOLS) and out[1]["error"]["code"] == -32700
    r = subprocess.run([sys.executable, "-m", "jobagent.mcp_server"], capture_output=True, text=True, timeout=60,
                       env={**__import__("os").environ, "JOBPILOT_TOKEN": "t", "JOBPILOT_URL": "http://example.com"})
    assert r.returncode and "https" in r.stderr
