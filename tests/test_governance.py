import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from agenthub_governance import Ledger, Conflict, Missing, ZERO
from governance_api import router


class GovernanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / "ledger.db")
        self.ledger = Ledger(self.path)

    def test_default_deny_and_explicit_modes(self):
        for i, (tool, status) in enumerate([
            ("unknown", "denied"), ("read", "permitted"),
            ("write", "review_required"), ("delete", "denied")]):
            result = self.ledger.propose(str(i), tool, {}, {
                "read": "allow", "write": "review", "delete": "deny"})
            self.assertEqual(result["status"], status)
        self.assertEqual(self.ledger.verify()["events"], 4)

    def test_review_bound_to_exact_receipt_and_idempotent(self):
        proposal = self.ledger.propose("one", "send", {"a": 1}, {"send": "review"})
        with self.assertRaises(Conflict):
            self.ledger.review("one", "approved", ZERO)
        approved = self.ledger.review("one", "approved", proposal["receipt_hash"])
        self.assertEqual(approved, self.ledger.review("one", "approved", proposal["receipt_hash"]))
        self.assertEqual(approved, self.ledger.propose("one", "send", {"a": 1}, {}))
        with self.assertRaises(Conflict):
            self.ledger.review("one", "rejected", proposal["receipt_hash"])
        with self.assertRaises(Conflict):
            self.ledger.propose("one", "send", {"a": 2}, {})
        self.assertEqual(len(self.ledger.history("one")), 2)
        self.assertTrue(self.ledger.verify(approved["receipt_hash"])["valid"])

    def test_denied_proposals_cannot_be_approved(self):
        denied = self.ledger.propose("x", "unknown", {}, {})
        with self.assertRaises(Conflict):
            self.ledger.review("x", "approved", denied["receipt_hash"])
        with self.assertRaises(Missing):
            self.ledger.history("missing")

    def test_concurrent_duplicate_requests(self):
        def submit(_):
            return self.ledger.propose("same", "read", {"k": 1}, {"read": "allow"})
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(submit, range(20)))
        self.assertEqual(len({r["receipt_hash"] for r in results}), 1)
        self.assertEqual(self.ledger.verify()["events"], 1)

    def test_tampering_and_external_anchor(self):
        receipt = self.ledger.propose("a", "read", {}, {})
        self.assertFalse(self.ledger.verify(ZERO)["valid"])
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE governance_events SET body=replace(body,'default deny','modified')")
        self.assertFalse(self.ledger.verify(receipt["receipt_hash"])["valid"])

    def test_inputs_not_retained_and_invalid_policy_rejected(self):
        self.ledger.propose("a", "read", {"secret": "unique-private-value"}, {})
        self.assertNotIn("unique-private-value", str(self.ledger.history("a")))
        with self.assertRaises(ValueError):
            self.ledger.propose("b", "read", {}, {"read": "maybe"})
        with self.assertRaises(ValueError):
            self.ledger.propose("bad identifier", "read", {}, {})
        with self.assertRaises(ValueError):
            self.ledger.propose("b", "read", {"data": "x" * 70000}, {})

    def test_api_review_requires_independent_credential(self):
        app = FastAPI()
        app.include_router(router)
        client = TestClient(app)
        with patch.dict(os.environ, {"DATABASE_PATH": self.path,
                "AGENTHUB_POLICY": '{"publish":"review"}',
                "AGENTHUB_REVIEW_TOKEN": "review-secret", "API_TOKEN": "api-secret"}):
            response = client.post("/api/governance/proposals", json={
                "request_id": "p1", "tool": "publish", "arguments": {"id": 1}})
            self.assertEqual(response.status_code, 200)
            review = {"verdict": "approved", "proposal_hash": response.json()["receipt_hash"]}
            path = "/api/governance/proposals/p1/review"
            self.assertEqual(client.post(path, json=review).status_code, 401)
            self.assertEqual(client.post(path, json=review,
                headers={"X-Review-Token": "api-secret"}).status_code, 401)
            with patch.dict(os.environ, {"AGENTHUB_REVIEW_TOKEN": "api-secret"}):
                self.assertEqual(client.post(path, json=review,
                    headers={"X-Review-Token": "api-secret"}).status_code, 503)
            response = client.post(path, json=review, headers={"X-Review-Token": "review-secret"})
            self.assertEqual(response.json()["status"], "approved")
            self.assertTrue(client.get("/api/governance/verify").json()["valid"])
