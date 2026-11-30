import sqlite3,unittest
from kepler_activation import provision,AGENT_ID,AGENT_NAME
from agent_api import digest

class KeplerActivationTests(unittest.TestCase):
    def test_restart(self):
        c=sqlite3.connect(":memory:")
        c.execute("CREATE TABLE agents(id TEXT PRIMARY KEY,name TEXT,secret_hash TEXT,active INTEGER)")
        c.execute("CREATE TABLE connector_grants(agent TEXT PRIMARY KEY)")
        c.execute("INSERT INTO agents VALUES(?,?,?,1)",(AGENT_ID,AGENT_NAME,digest("old")))
        key="x"*32
        with self.assertRaises(ValueError):provision(c,"weak")
        token=provision(c,key)
        self.assertEqual(provision(c,key),token)
        self.assertEqual(c.execute("SELECT secret_hash FROM agents").fetchone()[0],digest(token))
        self.assertEqual(c.execute("SELECT COUNT(*) FROM agents").fetchone()[0],1)
        with self.assertRaises(ValueError):provision(c,"y"*32)
        c.execute("UPDATE agents SET secret_hash=?",(digest("replacement"),))
        with self.assertRaises(ValueError):provision(c,key)
        self.assertEqual(c.execute("SELECT secret_hash FROM agents").fetchone()[0],digest("replacement"))
        c.close()
