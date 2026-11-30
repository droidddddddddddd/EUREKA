import unittest
from manuscript_pdf import pdf
class PDFTests(unittest.TestCase):
    def test_public_and_private_exports(self):
        d=dict(title="Synthetic report < & >",notice="Not verified",evidence_sha256="a"*64,sha256="b"*64,sections=[dict(title="Summary",content="<img src='file:///nonexistent'/> & synthetic text\n"+ "x"*200)])
        for public in (False,True):
            result=pdf(dict(d,public_summary=public))
            self.assertTrue(result.startswith(b"%PDF-"))
            self.assertTrue(result.rstrip().endswith(b"%%EOF"))
            self.assertIn(b"EUREKA unverified public summary" if public else b"EUREKA unverified research draft",result)
    def test_export_limit(self):
        d=dict(title="Synthetic",notice="Not verified",evidence_sha256="a"*64,sha256="b"*64,sections=[dict(title="Summary",content="x"*200001)])
        with self.assertRaises(ValueError):pdf(d)
