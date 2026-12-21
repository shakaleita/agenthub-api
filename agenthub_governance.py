"""Deterministic decision receipts. No tool execution or model calls."""
import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

ZERO = "0" * 64
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}\Z")
MODES = {"allow": "permitted", "review": "review_required", "deny": "denied"}


class Conflict(ValueError):
    pass


class Missing(LookupError):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode("ascii")).hexdigest()


def valid_name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError("invalid request identifier or tool name")


class Ledger:
    def __init__(self, database):
        self.database = database

    @contextmanager
    def transaction(self, write=False):
        db = sqlite3.connect(self.database, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("""CREATE TABLE IF NOT EXISTS governance_events (
                seq INTEGER PRIMARY KEY, request_id TEXT NOT NULL,
                body TEXT NOT NULL, previous TEXT NOT NULL, hash TEXT NOT NULL)""")
            db.execute("""CREATE INDEX IF NOT EXISTS governance_request_idx
                          ON governance_events(request_id, seq)""")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _events(db, request_id):
        return db.execute(
            "SELECT * FROM governance_events WHERE request_id=? ORDER BY seq",
            (request_id,)).fetchall()

    @staticmethod
    def _receipt(row):
        return {**json.loads(row["body"]), "sequence": row["seq"],
                "previous_hash": row["previous"], "receipt_hash": row["hash"]}

    @staticmethod
    def _append(db, body):
        last = db.execute("SELECT seq, hash FROM governance_events ORDER BY seq DESC LIMIT 1").fetchone()
        seq, previous = (last["seq"] + 1, last["hash"]) if last else (1, ZERO)
        body = {**body, "recorded_at": datetime.now(timezone.utc).isoformat()}
        proof = digest({"sequence": seq, "previous": previous, "body": body})
        db.execute("INSERT INTO governance_events VALUES (?,?,?,?,?)",
                   (seq, body["request_id"], canonical(body), previous, proof))
        return {**body, "sequence": seq, "previous_hash": previous, "receipt_hash": proof}

    def propose(self, request_id, tool, arguments, policy):
        valid_name(request_id)
        valid_name(tool)
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be an object")
        if not isinstance(policy, dict) or len(policy) > 1000:
            raise ValueError("invalid policy")
        for name, mode in policy.items():
            valid_name(name)
            if not isinstance(mode, str) or mode not in MODES:
                raise ValueError("invalid policy mode")
        if len(canonical(arguments)) > 65536:
            raise ValueError("arguments exceed 64 KiB canonical size")
        input_hash = digest(arguments)
        with self.transaction(write=True) as db:
            events = self._events(db, request_id)
            if events:
                first = self._receipt(events[0])
                if (first["tool"], first["arguments_hash"]) != (tool, input_hash):
                    raise Conflict("request identifier already bound to different input")
                return self._receipt(events[-1])
            mode = policy.get(tool, "deny")
            return self._append(db, {
                "request_id": request_id, "event": "proposal", "tool": tool,
                "arguments_hash": input_hash, "policy_hash": digest(policy),
                "policy_mode": mode, "status": MODES[mode],
                "reason": "explicit policy" if tool in policy else "default deny",
            })

    def review(self, request_id, verdict, expected_hash):
        valid_name(request_id)
        if verdict not in ("approved", "rejected"):
            raise ValueError("invalid verdict")
        with self.transaction(write=True) as db:
            events = self._events(db, request_id)
            if not events:
                raise Missing("proposal not found")
            first, last = self._receipt(events[0]), self._receipt(events[-1])
            if expected_hash != first["receipt_hash"]:
                raise Conflict("review does not match proposal receipt")
            if last["event"] == "review" and last["status"] == verdict:
                return last
            if last["status"] != "review_required":
                raise Conflict("proposal is not awaiting review")
            return self._append(db, {
                "request_id": request_id, "event": "review", "tool": first["tool"],
                "arguments_hash": first["arguments_hash"], "policy_hash": first["policy_hash"],
                "policy_mode": first["policy_mode"], "proposal_hash": expected_hash,
                "status": verdict, "reason": "operator review",
            })

    def history(self, request_id):
        valid_name(request_id)
        with self.transaction() as db:
            events = self._events(db, request_id)
            if not events:
                raise Missing("proposal not found")
            return [self._receipt(row) for row in events]

    def verify(self, expected_head=None):
        previous, count = ZERO, 0
        with self.transaction() as db:
            for row in db.execute("SELECT * FROM governance_events ORDER BY seq"):
                try:
                    body = json.loads(row["body"])
                    count += 1
                    actual = digest({"sequence": row["seq"], "previous": previous, "body": body})
                    if (row["seq"] != count or row["previous"] != previous
                            or row["hash"] != actual or row["request_id"] != body["request_id"]):
                        raise ValueError("chain mismatch")
                except (ValueError, TypeError, KeyError):
                    return {"valid": False, "first_invalid_sequence": row["seq"]}
                previous = actual
        return {"valid": expected_head is None or previous == expected_head,
                "events": count, "head": previous,
                "external_anchor_checked": expected_head is not None}
