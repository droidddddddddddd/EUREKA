import sqlite3,unittest,io,zipfile,json
from scientific_publications import propose,release,withdraw,public
from public_archive_search import search
from public_archive_packages import build
from public_archive_attribution import record,retrieve
class ArchiveTests(unittest.TestCase):
    def test_release_lifecycle(self):
        c=sqlite3.connect(":memory:")
        c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY)")
        c.execute("INSERT INTO missions VALUES('m')")
        body=dict(title="Number theory",abstract="Example",method="Method",findings="Finding",limitations="Limit",sources="Source")
        pid=propose(c,"m","a",body)["id"]
        self.assertIsNone(public(c,pid))
        self.assertEqual(search(c)["results"],[])
        with self.assertRaises(ValueError):release(c,pid,body)
        release(c,pid,body,True)
        self.assertEqual(search(c,"number")["results"][0]["id"],pid)
        record(c,pid,dict(display_name="Researcher",role="author",contribution="Example",evidence_reference="Reference"),True)
        self.assertEqual(len(retrieve(c,pid)),1)
        with zipfile.ZipFile(io.BytesIO(build(c,pid))) as z:
            self.assertFalse(json.loads(z.read("manifest.json"))["scientifically_verified"])
        withdraw(c,pid)
        self.assertIsNone(build(c,pid))
        self.assertEqual(retrieve(c,pid),[])
        self.assertEqual(search(c)["results"],[])
        c.close()
