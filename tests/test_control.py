import hashlib
import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from pathlib import Path
from agenthub_lab import simulate, benchmark
from model_router import run_model, reserve, metrics, BudgetExceeded, DuplicateRun


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = str(Path(self.tmp.name)/"test.db")

    def test_simulations(self):
        self.assertEqual(benchmark()["passed"], benchmark()["total"])
        self.assertEqual(simulate("delete","delete","allow")["decision"], "review_required")
        self.assertEqual(simulate("read","read","deny")["decision"], "denied")

    def test_scoped_identity_and_model_routing(self):
        records = {"demo":{"token_sha256":hashlib.sha256(b"test").hexdigest(),
                            "providers":["offline_words"],"budget_microusd":0}}
        with patch.dict(os.environ,{"AGENTHUB_AGENTS":json.dumps(records),"AGENTHUB_MODELS":"{}"}):
            with self.assertRaises(PermissionError):
                run_model(self.path,"demo","bad","r1",["offline_words"],"one two")
            result = run_model(self.path,"demo","test","r1",["offline_echo","offline_words"],"one two")
            self.assertEqual(result["output"],"2")
            with self.assertRaises(DuplicateRun):
                run_model(self.path,"demo","test","r1",["offline_words"],"one two")
        self.assertEqual(metrics(self.path)[0]["runs"],1)

    def test_concurrent_budget(self):
        def attempt(i):
            try:
                reserve(self.path,"agent",str(i),"test",10,30,"hash")
                return True
            except BudgetExceeded:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt,range(12))),3)
        self.assertEqual(metrics(self.path)[0]["reserved_microusd"],30)

    def test_no_secret_or_provider_key_in_metrics(self):
        reserve(self.path,"agent","r","test",2,5,"hash")
        self.assertNotIn("agent", str(metrics(self.path)))
