import os, unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class BootCheckTests(unittest.TestCase):
    def test_start_defaults_to_fast_boot_with_full_opt_in(self):
        src = (ROOT / "start.py").read_text()
        self.assertIn('os.getenv("EUREKA_BOOT_TESTS","fast")', src)
        self.assertIn('"-m","boot_check"', src)
        self.assertIn('"unittest","discover","-s","tests"', src)  # full mode preserved

    def test_ci_still_runs_full_suite(self):
        wf = (ROOT / ".github/workflows/validation.yml").read_text()
        self.assertIn("unittest discover -s tests", wf)

    def test_sqlite_storage_and_routes(self):
        import boot_check
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DATABASE_URL", None)
            st = boot_check.check_storage(attempts=1)
            self.assertTrue(st["ok"], st)

    def test_storage_failure_reports_class_only(self):
        import boot_check
        with patch("storage.connect", side_effect=RuntimeError("postgresql://user:secret@host/db")):
            st = boot_check.check_storage(attempts=1, delay=0)
        self.assertFalse(st["ok"])
        self.assertEqual(st["error"], "RuntimeError")
        self.assertNotIn("secret", str(st))

    def test_pool_stats_sqlite(self):
        from storage import pool_stats
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("DATABASE_URL", None)
            self.assertEqual(pool_stats(), {"enabled": False, "reason": "sqlite"})
