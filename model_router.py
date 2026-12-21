"""Private model router with bounded local reservations and per-agent identity."""
import hashlib
import hmac
import json
import os
import sqlite3
import time
import urllib.error
import urllib.request
from agenthub_governance import Ledger, valid_name, digest


class BudgetExceeded(ValueError):
    pass


class DuplicateRun(ValueError):
    pass


class ProviderFailure(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def authenticate(identity, token):
    valid_name(identity)
    agents = json.loads(os.getenv("AGENTHUB_AGENTS", "{}"))
    record = agents.get(identity)
    if not isinstance(record, dict) or not token:
        raise PermissionError("unknown agent or invalid token")
    expected = record.get("token_sha256", "")
    if not isinstance(expected, str) or not hmac.compare_digest(
            hashlib.sha256(token.encode()).hexdigest(), expected):
        raise PermissionError("unknown agent or invalid token")
    if record.get("disabled", False):
        raise PermissionError("agent disabled")
    return record


def reserve(path, identity, run_id, provider, amount, limit, prompt_hash):
    if type(amount) is not int or type(limit) is not int or amount < 0 or limit < 0:
        raise ValueError("invalid budget configuration")
    valid_name(run_id)
    with Ledger(path).transaction(write=True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS model_runs (
            agent TEXT NOT NULL, run_id TEXT NOT NULL, provider TEXT NOT NULL,
            reserved INTEGER NOT NULL, prompt_hash TEXT NOT NULL,
            state TEXT NOT NULL, elapsed_ms INTEGER,
            PRIMARY KEY(agent,run_id))""")
        if db.execute("SELECT 1 FROM model_runs WHERE agent=? AND run_id=?",
                      (identity, run_id)).fetchone():
            raise DuplicateRun("run already reserved; no duplicate dispatch")
        used = db.execute("SELECT COALESCE(SUM(reserved),0) FROM model_runs WHERE agent=?",
                          (identity,)).fetchone()[0]
        if used + amount > limit:
            raise BudgetExceeded("agent reservation budget exhausted")
        db.execute("INSERT INTO model_runs VALUES (?,?,?,?,?,'reserved',NULL)",
                   (identity, run_id, provider, amount, prompt_hash))


def complete(path, identity, run_id, state, elapsed):
    with Ledger(path).transaction(write=True) as db:
        db.execute("UPDATE model_runs SET state=?, elapsed_ms=? WHERE agent=? AND run_id=?",
                   (state, elapsed, identity, run_id))


def provider_config():
    config = json.loads(os.getenv("AGENTHUB_MODELS", "{}"))
    if not isinstance(config, dict):
        raise ValueError("invalid models configuration")
    return {"offline_echo": {"kind": "echo", "reserve_microusd": 0},
            "offline_words": {"kind": "words", "reserve_microusd": 0}, **config}


def invoke_provider(config, prompt):
    kind = config["kind"]
    if kind == "echo":
        return prompt
    if kind == "words":
        return str(len(prompt.split()))
    if kind not in ("openai", "anthropic", "xai"):
        raise ValueError("unknown provider kind")
    if os.getenv("AGENTHUB_ENABLE_PAID_MODELS") != "1":
        raise PermissionError("external model calls disabled")
    targets = {
        "openai": ("https://api.openai.com/v1/chat/completions", "OPENAI_API_KEY"),
        "xai": ("https://api.x.ai/v1/chat/completions", "XAI_API_KEY"),
        "anthropic": ("https://api.anthropic.com/v1/messages", "ANTHROPIC_API_KEY"),
    }
    endpoint, env = targets[kind]
    key = os.getenv(env)
    if not key:
        raise PermissionError("provider key missing")
    model = config["model"]
    max_tokens = config.get("max_output_tokens", 128)
    if type(max_tokens) is not int or not 1 <= max_tokens <= 1024:
        raise ValueError("invalid output limit")
    body = {"model": model, "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}]}
    headers = {"Content-Type": "application/json"}
    if kind == "anthropic":
        headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
    else:
        headers["Authorization"] = "Bearer " + key
    request = urllib.request.Request(endpoint, data=json.dumps(body).encode(), headers=headers)
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=20) as response:
            raw = response.read(1048577)
        if len(raw) > 1048576:
            raise ProviderFailure("provider response too large")
        payload = json.loads(raw)
        if kind == "anthropic":
            output = "\n".join(c["text"] for c in payload["content"] if c.get("type") == "text")
        else:
            output = payload["choices"][0]["message"]["content"]
        if not isinstance(output, str):
            raise ProviderFailure("provider did not return text")
        return output
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise ProviderFailure("provider response unavailable") from exc


def run_model(path, identity, token, run_id, candidates, prompt):
    record = authenticate(identity, token)
    if not isinstance(prompt, str) or not 1 <= len(prompt) <= 4000:
        raise ValueError("invalid prompt")
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= 8:
        raise ValueError("invalid candidate list")
    configs = provider_config()
    allowed = record.get("providers", [])
    chosen = next((p for p in candidates if p in allowed and p in configs), None)
    if chosen is None:
        raise PermissionError("no authorized configured candidate")
    config = configs[chosen]
    amount = config.get("reserve_microusd")
    if config.get("kind") not in ("echo", "words") and (type(amount) is not int or amount <= 0):
        raise ValueError("paid provider requires positive reservation")
    reserve(path, identity, run_id, chosen, amount, record["budget_microusd"], digest(prompt))
    start = time.monotonic()
    try:
        output = invoke_provider(config, prompt)
    except Exception:
        complete(path, identity, run_id, "failed", round((time.monotonic()-start)*1000))
        raise
    elapsed = round((time.monotonic()-start)*1000)
    complete(path, identity, run_id, "completed", elapsed)
    return {"run_id": run_id, "provider": chosen, "output": output,
            "reserved_microusd": amount, "elapsed_ms": elapsed,
            "cost_kind": "operator-configured reservation, not billed cost"}


def metrics(path):
    with Ledger(path).transaction(write=True) as db:
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='model_runs'").fetchone()
        if not exists:
            return []
        return [dict(r) for r in db.execute("""SELECT provider, state, COUNT(*) AS runs,
            SUM(reserved) AS reserved_microusd, AVG(elapsed_ms) AS mean_ms
            FROM model_runs GROUP BY provider,state ORDER BY provider,state""")]
