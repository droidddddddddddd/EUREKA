import os
import sqlite3
import unittest
from contextlib import contextmanager
from unittest.mock import patch
import engine

class ResidentBudgetTests(unittest.TestCase):
    def test_exhausted_budget_blocks_network_for_both_providers(self):
        db=sqlite3.connect(":memory:")
        db.execute("CREATE TABLE budget(day TEXT PRIMARY KEY,calls INTEGER)")
        @contextmanager
        def connect():
            with db:
                yield db
        env={"DAILY_CALL_LIMIT":"0","OPENROUTER_API_KEY":"fixture",
             "GEMINI_API_KEY":"fixture","GEMINI_FREE_MODEL":"fixture",
             "GEMINI_FREE_PROJECT_CONFIRMED":"true"}
        try:
            with patch.dict(os.environ,env,clear=True), patch.object(engine,"connect",connect), patch.object(engine.urllib.request,"urlopen") as network:
                for provider in ("openrouter","gemini"):
                    with self.assertRaises(engine.BudgetExhausted):
                        engine.ask("Researcher","fixture",provider)
                network.assert_not_called()
        finally:
            db.close()
