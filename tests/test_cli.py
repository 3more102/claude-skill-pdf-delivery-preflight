import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import shutil

ROOT=pathlib.Path(__file__).resolve().parents[1]
CLI=ROOT/".claude/skills/pdf-delivery-preflight/scripts/preflight.py"
sys.path.insert(0,str(ROOT/"examples"))
from make_demo import write_pdf

@unittest.skipUnless(shutil.which("pdftoppm") and shutil.which("pdfinfo"), "Poppler required")
class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.d=pathlib.Path(self.tmp.name)
        self.pdf=self.d/"report selected.pdf"
        self.out=self.d/"new output"
    def tearDown(self):
        self.tmp.cleanup()
    def call(self, expected, pdf=None, out=None):
        return subprocess.run([sys.executable,str(CLI),"--pdf",str(pdf or self.pdf),
          "--expected-pages",str(expected),"--output",str(out or self.out)],
          capture_output=True,text=True,timeout=105)
    def report(self):
        return json.loads((self.out/"report.json").read_text())
    def test_visible_text_free_vector_and_raster(self):
        write_pdf(self.pdf,["vector","raster"])
        original=self.pdf.read_bytes()
        p=self.call(2)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual([r["status"] for r in self.report()["pages"]],["VISIBLE","VISIBLE"])
        self.assertEqual(original,self.pdf.read_bytes())
        self.assertTrue((self.out/"page-001.ppm").is_file())
    def test_blank_and_review_combined(self):
        write_pdf(self.pdf,["vector","raster","blank","faint","sparse"])
        p=self.call(5)
        self.assertEqual(p.returncode,1,p.stderr)
        self.assertEqual([r["status"] for r in self.report()["pages"]],
                         ["VISIBLE","VISIBLE","BLANK_RENDER","REVIEW_SPARSE_OR_FAINT","REVIEW_SPARSE_OR_FAINT"])
        self.assertEqual(self.report()["status"],"BLANK_RENDER")
    def test_faint_only(self):
        write_pdf(self.pdf,["faint"])
        self.assertEqual(self.call(1).returncode,1)
        self.assertEqual(self.report()["status"],"REVIEW_SPARSE_OR_FAINT")
    def test_blank_only(self):
        write_pdf(self.pdf,["blank"])
        self.assertEqual(self.call(1).returncode,1)
        self.assertEqual(self.report()["pages"][0]["nonwhite_pixels"],0)
    def test_count_too_high(self):
        write_pdf(self.pdf,["vector"])
        self.assertEqual(self.call(2).returncode,2)
        self.assertEqual(self.report()["status"],"COUNT_MISMATCH")
        self.assertEqual(self.report()["pages"],[])
    def test_count_too_low(self):
        write_pdf(self.pdf,["vector","raster"])
        self.assertEqual(self.call(1).returncode,2)
        self.assertEqual(self.report()["actual_pages"],2)
    def test_malformed_pdf_header_kept(self):
        self.pdf.write_bytes(b"%PDF-1.4\nnot a valid document")
        self.assertEqual(self.call(1).returncode,2)
        self.assertFalse(self.out.exists())
    def test_non_pdf(self):
        self.pdf.write_bytes(b"not a PDF")
        self.assertEqual(self.call(1).returncode,2)
        self.assertFalse(self.out.exists())
    def test_no_overwrite(self):
        write_pdf(self.pdf,["vector"])
        self.out.mkdir(); sentinel=self.out/"keep"; sentinel.write_text("unchanged")
        self.assertEqual(self.call(1).returncode,2)
        self.assertEqual(sentinel.read_text(),"unchanged")
        self.assertEqual(len(list(self.out.iterdir())),1)
    def test_symlink_refused(self):
        original=self.d/"real.pdf"; write_pdf(original,["vector"])
        self.pdf.symlink_to(original)
        self.assertEqual(self.call(1).returncode,2)
        self.assertFalse(self.out.exists())
    def test_missing_parent(self):
        write_pdf(self.pdf,["vector"])
        self.assertEqual(self.call(1,out=self.d/"no"/"here").returncode,2)
    def test_zero_expected(self):
        write_pdf(self.pdf,["vector"])
        self.assertEqual(self.call(0).returncode,2)
        self.assertFalse(self.out.exists())
    def test_large_expected(self):
        write_pdf(self.pdf,["vector"])
        self.assertEqual(self.call(41).returncode,2)
        self.assertFalse(self.out.exists())
    def test_too_many_actual_pages(self):
        write_pdf(self.pdf,["blank"]*41)
        self.assertEqual(self.call(40).returncode,2)
        self.assertFalse(self.out.exists())
    def test_oversized_file(self):
        with self.pdf.open("wb") as f:
            f.write(b"%PDF-1.4")
            f.truncate(25*1024*1024+1)
        self.assertEqual(self.call(1).returncode,2)
        self.assertFalse(self.out.exists())
    def test_missing_pdf(self):
        self.assertEqual(self.call(1).returncode,2)
        self.assertFalse(self.out.exists())
    def test_repeat_reproducible(self):
        write_pdf(self.pdf,["vector"])
        other=self.d/"second"
        self.assertEqual(self.call(1).returncode,0)
        self.assertEqual(self.call(1,out=other).returncode,0)
        self.assertEqual((self.out/"report.json").read_bytes(),(other/"report.json").read_bytes())
        self.assertEqual((self.out/"page-001.ppm").read_bytes(),(other/"page-001.ppm").read_bytes())

if __name__=="__main__":
    unittest.main()
