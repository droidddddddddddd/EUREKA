import unittest,tempfile,os
from unittest.mock import patch
import engine
class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=engine.DB
        engine.DB=os.path.join(self.tmp.name,"test.db")
    def tearDown(self):
        engine.DB=self.old
        self.tmp.cleanup()
    def test_experiment(self):
        a=engine.experiment()
        self.assertEqual(a,engine.experiment())
        self.assertLess(abs(a["mean"]),0.1)
        self.assertLess(abs(a["variance"]-1),0.15)
    def test_deduplication(self):
        engine.submit("A mathematical question")
        engine.submit("A  mathematical question")
        with engine.connect() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM missions").fetchone()[0],1)
    def test_recovery(self):
        engine.submit("A mathematical question")
        with engine.connect() as c:c.execute("UPDATE missions SET status='running'")
        engine.recover()
        with engine.connect() as c:self.assertEqual(c.execute("SELECT status FROM missions").fetchone()[0],"queued")
    def test_cycle(self):
        engine.submit("A mathematical question")
        with patch.object(engine,"ask",side_effect=["proposal","blind analysis","critique","review","A new mathematical question"]) as ask:
            self.assertTrue(engine.run_once())
            self.assertEqual(ask.call_count,5)
        with engine.connect() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM missions WHERE status='reviewed_unverified'").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT count(*) FROM missions WHERE status='queued'").fetchone()[0],1)
    def test_checkpoint(self):
        self.assertEqual(engine.stage("m","role",lambda:"first"),"first")
        self.assertEqual(engine.stage("m","role",lambda:"second"),"first")
if __name__=="__main__":unittest.main()
