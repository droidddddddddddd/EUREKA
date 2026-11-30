import ast,pathlib,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class PublicProofRoutes(unittest.TestCase):
    def test_route_imports(self):
        app=ast.parse((ROOT/"app.py").read_text())
        api=ast.parse((ROOT/"agent_api.py").read_text())
        names={n.name for n in api.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
        routes={"proof_lab_progression","proof_researcher","proof_receipt","proof_lab_activity"}
        found=set()
        for n in app.body:
            if isinstance(n,ast.FunctionDef) and n.name in routes:
                found.add(n.name)
                imports={a.name for x in ast.walk(n) if isinstance(x,ast.ImportFrom) and x.module=="agent_api" for a in x.names}
                self.assertIn("db",imports)
                self.assertTrue(imports<=names,imports-names)
                self.assertFalse(any(isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id=="profile_schema" for x in ast.walk(n)))
        self.assertEqual(found,routes)
        db=next(n for n in api.body if isinstance(n,ast.FunctionDef) and n.name=="db")
        self.assertTrue(any(isinstance(x,ast.Constant) and isinstance(x.value,str) and "CREATE TABLE IF NOT EXISTS public_profiles" in x.value for x in ast.walk(db)))
if __name__=="__main__":unittest.main()
