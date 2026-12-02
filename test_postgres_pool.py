import os, unittest, uuid
from unittest.mock import patch


@unittest.skipUnless(os.getenv("EUREKA_TEST_POSTGRES"), "Disposable PostgreSQL CI database required")
class PostgresPoolTests(unittest.TestCase):
    def setUp(self):
        import storage
        storage.close_pool()
        self.storage = storage
        self.env = patch.dict(os.environ, {"DATABASE_URL": os.environ["EUREKA_TEST_POSTGRES"]})
        self.env.start()

    def tearDown(self):
        self.storage.close_pool()
        self.env.stop()

    def test_reuses_connections(self):
        s = self.storage
        for _ in range(20):
            with s.connect("unused") as c:
                self.assertEqual(c.execute("SELECT 1").fetchone()[0], 1)
        st = s.pool_stats()
        self.assertTrue(st["enabled"] and st["opened"])
        self.assertLessEqual(st["connections_num"], 2)
        self.assertGreaterEqual(st["requests_num"], 20)

    def test_nested_connections(self):
        s = self.storage
        with s.connect("u") as a, s.connect("u") as b, s.connect("u") as c:
            pids = {x.execute("SELECT pg_backend_pid()").fetchone()[0] for x in (a, b, c)}
        self.assertEqual(len(pids), 3)

    def test_ddl_cached_only_after_commit(self):
        s = self.storage
        t = "pool_ddl_" + uuid.uuid4().hex[:8]
        try:
            with self.assertRaises(RuntimeError):
                with s.connect("u") as c:
                    c.execute("CREATE TABLE IF NOT EXISTS %s(x BIGINT)" % t)
                    raise RuntimeError("rollback")
            # Rolled back: must be created again, not skipped.
            with s.connect("u") as c:
                c.execute("CREATE TABLE IF NOT EXISTS %s(x BIGINT)" % t)
                c.execute("INSERT INTO %s VALUES(?)" % t, (1,))
            with s.connect("u") as c:
                self.assertIsInstance(c.execute("CREATE TABLE IF NOT EXISTS %s(x BIGINT)" % t), s._NoopCursor)
                self.assertEqual(c.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0], 1)
        finally:
            with s.connect("u") as c:
                c.conn.execute("DROP TABLE IF EXISTS %s" % t)

    def test_uncommitted_work_not_leaked_between_checkouts(self):
        s = self.storage
        t = "pool_tx_" + uuid.uuid4().hex[:8]
        try:
            with s.connect("u") as c:
                c.execute("CREATE TABLE IF NOT EXISTS %s(x BIGINT)" % t)
            c = s.connect("u")
            c.execute("INSERT INTO %s VALUES(?)" % t, (7,))
            c.close()  # returned without commit: pool must roll back
            with s.connect("u") as c:
                self.assertEqual(c.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0], 0)
                c.execute("BEGIN IMMEDIATE")  # advisory xact lock released at commit
            with s.connect("u") as c:
                self.assertTrue(c.execute("SELECT pg_try_advisory_xact_lock(726104)").fetchone()[0])
        finally:
            with s.connect("u") as c:
                c.conn.execute("DROP TABLE IF EXISTS %s" % t)

    def test_reconnects_after_server_side_disconnect(self):
        s = self.storage
        with s.connect("u") as c:
            pid = c.execute("SELECT pg_backend_pid()").fetchone()[0]
        import psycopg
        with psycopg.connect(os.environ["EUREKA_TEST_POSTGRES"], autocommit=True) as killer:
            killer.execute("SELECT pg_terminate_backend(%s)", (pid,))
        # The checkout check discards the dead connection and opens a fresh one.
        for _ in range(3):
            with s.connect("u") as c:
                self.assertEqual(c.execute("SELECT 1").fetchone()[0], 1)

    def test_pool_off_escape_hatch(self):
        s = self.storage
        with patch.dict(os.environ, {"EUREKA_DB_POOL": "off"}):
            with s.connect("u") as c:
                self.assertFalse(c._pooled)
                self.assertEqual(c.execute("SELECT 1").fetchone()[0], 1)
            self.assertEqual(s.pool_stats()["enabled"], False)

    def test_app_health_reports_pool(self):
        from app import app
        r = app.test_client().get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json["db_pool"]["enabled"])
        self.assertNotIn("postgresql://", r.get_data(as_text=True))

    def test_boot_check(self):
        import boot_check
        self.assertTrue(boot_check.check_storage(attempts=1)["attempts"] == 1)


if __name__ == "__main__":
    unittest.main()
