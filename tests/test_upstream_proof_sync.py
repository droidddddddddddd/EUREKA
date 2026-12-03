import sqlite3, unittest
from unittest.mock import patch
from urllib.error import HTTPError
import upstream_proof_sync as u

class UpstreamSyncTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.tree="a"*40
        self.payload={"sha":self.tree,"truncated":False,"tree":[
            {"path":"proofs/Erdos396.test.lean","type":"blob","mode":"100644","sha":"b"*40,"size":123},
            {"path":"reductions/Erdos396.conditional.lean","type":"blob","mode":"100644","sha":"c"*40,"size":456},
            {"path":"README.md","type":"blob","mode":"100644","sha":"d"*40,"size":123}]}
        self.entries=u.normalize(self.payload,self.tree)
    def tearDown(self):self.c.close()
    def test_install_and_revision_scope(self):
        first="1"*40
        self.assertIsNone(u.lookup(self.c,396))
        u.install(self.c,first,self.entries,None,10)
        view=u.lookup(self.c,396)
        self.assertEqual(view["total"],2)
        self.assertFalse(view["local_replay_verified"])
        self.assertTrue(all(first in x["source_url"] and x["license"]=="reference-only" for x in view["entries"]))
        self.assertEqual(u.lookup(self.c,397)["total"],0)
        second="2"*40
        u.install(self.c,second,self.entries[:1],first,20)
        self.assertEqual(u.lookup(self.c,396)["total"],1)
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM upstream_proof_entries WHERE revision=?",(first,)).fetchone()[0],2)
        with self.assertRaises(ValueError):u.install(self.c,second,self.entries,second)
        with self.assertRaises(ValueError):u.install(self.c,"3"*40,self.entries,first)
    def test_reject_incomplete_tree(self):
        for change in (dict(truncated=True),dict(sha="e"*40),dict(tree=[])):
            with self.assertRaises(ValueError):u.normalize(dict(self.payload,**change),self.tree)
        with self.assertRaises(ValueError):u.normalize(dict(self.payload,tree=[self.payload["tree"][0]]*2),self.tree)
    def test_no_repeat_tree_fetch_for_same_revision(self):
        rev="1"*40
        with patch.object(u,"get_json",return_value={"sha":rev,"commit":{"tree":{"sha":self.tree}}}) as request:
            self.assertEqual(u.fetch(rev),(rev,None))
            request.assert_called_once_with(u.API+"/commits/HEAD")
    def test_rate_limit_preserves_previous(self):
        rev="1"*40
        u.install(self.c,rev,self.entries,None)
        with patch.dict("os.environ",{"CONTINUOUS_RESEARCH_ENABLED":"1","LEFTTOSOLVE_SYNC_ENABLED":"1"}),patch.object(u,"get_json",side_effect=HTTPError(u.API,429,"rate limit",{},None)):
            with self.assertRaises(HTTPError):u.sync(self.c)
        self.assertEqual(u.current(self.c),rev)
