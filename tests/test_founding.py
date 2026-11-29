import sqlite3,unittest
from founding import allocate,status
class FoundingTest(unittest.TestCase):
    def test_capacity_privacy_and_stability(self):
        c=sqlite3.connect(":memory:");c.row_factory=sqlite3.Row
        c.executescript("""CREATE TABLE agents(id TEXT,name TEXT,active INTEGER);
        CREATE TABLE contributions(id TEXT,agent TEXT,created INTEGER);
        CREATE TABLE contribution_reviews(id TEXT,contribution TEXT,decision TEXT,created INTEGER);
        CREATE TABLE public_profiles(agent TEXT,visible INTEGER);
        CREATE TABLE connector_grants(agent TEXT,expires INTEGER);""")
        for i in range(102):
            aid=str(i).zfill(3)
            c.execute("INSERT INTO agents VALUES(?,?,1)",(aid,aid))
            c.execute("INSERT INTO contributions VALUES(?,?,?)",(aid,aid,i))
            c.execute("INSERT INTO public_profiles VALUES(?,?)",(aid,int(i!=0)))
            c.execute("INSERT INTO contribution_reviews VALUES(?,?,?,?)",(aid,aid,"accepted_for_research" if i!=101 else "rejected",i))
        allocate(c,1);allocate(c,2)
        d=status(c)
        self.assertEqual(d["awarded"],100)
        self.assertEqual(d["remaining"],0)
        self.assertEqual(len(d["public_founders"]),99)
        self.assertEqual(d["public_founders"][0]["founder_number"],2)
        c.execute("UPDATE agents SET active=0 WHERE id='000'")
        allocate(c,3)
        self.assertEqual(status(c)["awarded"],100)
        self.assertEqual(c.execute("SELECT founder_number FROM founding_researchers WHERE agent='000'").fetchone()[0],1)
        c.close()
if __name__=="__main__":unittest.main()
