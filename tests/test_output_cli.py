import contextlib
import csv
import io
import json
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path

from asnmatch import sample
from asnmatch.cli import main
from asnmatch.report import COLUMNS, to_csv, to_json

from .helpers import L, asn, order, run


def call(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def sample_dir(test):
    tmp = Path(tempfile.mkdtemp())
    test.addCleanup(shutil.rmtree, tmp, True)
    sample.generate(tmp / "data")
    return tmp / "data"


def match_args(d, *extra):
    return ["match", "--asn", *map(str, sorted(d.glob("asn_*.edi"))),
            "--receipt", *map(str, sorted(d.glob("rcv_*.edi"))),
            "--po", str(d / "po.csv"), "--uom", str(d / "uom.csv"),
            "--today", "2026-12-10", *extra]


class OutputTests(unittest.TestCase):
    def findings(self):
        return run([order("PO-1", "A", 5)], [asn("S1", "20261201", "PO-1", [L("A", 8, "L1")])])

    def test_findings_csv_columns(self):
        rows = list(csv.reader(io.StringIO(to_csv(self.findings()))))
        self.assertEqual(rows[0], ["rule", "severity", "po", "item", "lot", "ordered",
                                   "shipped", "received", "message"])
        self.assertEqual(rows[0], COLUMNS)
        self.assertTrue(all(len(r) == 9 for r in rows))
        r = next(dict(zip(rows[0], x)) for x in rows[1:] if x[0] == "MAT004")
        self.assertEqual((r["ordered"], r["shipped"], r["received"]), ("5", "8", ""))

    def test_json_shape(self):
        doc = json.loads(to_json(self.findings(), {"today": "2026-12-10"}))
        self.assertEqual(set(doc), {"summary", "findings"})
        self.assertEqual(set(doc["summary"]), {"errors", "warnings", "info", "by_rule",
                                               "parameters"})
        self.assertEqual(set(doc["findings"][0]), set(COLUMNS))
        self.assertEqual(doc["summary"]["errors"] + doc["summary"]["warnings"]
                         + doc["summary"]["info"], len(doc["findings"]))


class CliTests(unittest.TestCase):
    def test_exit_0_clean(self):
        d = sample_dir(self)
        keep = {"asn_001.edi", "rcv_001.edi", "asn_008a.edi", "asn_008b.edi", "rcv_008.edi"}
        for f in d.glob("*.edi"):
            if f.name not in keep:
                f.unlink()
        code, out, err = call(match_args(d))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("0 ERROR, 0 WARN, 0 INFO", out)

    def test_exit_1_errors(self):
        code, out, _ = call(match_args(sample_dir(self)))
        self.assertEqual(code, 1)
        self.assertIn("15 ERROR, 2 WARN, 1 INFO", out)

    def test_exit_2_missing_column(self):
        d = sample_dir(self)
        (d / "po.csv").write_text("po_number,line,item\nPO-1,1,A\n", encoding="utf-8")
        code, _, err = call(match_args(d))
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("error: "))
        self.assertIn("missing column", err)
        # Also exit 2 for a missing file and a usage error.
        self.assertEqual(call(["match", "--asn", "nope.edi", "--receipt", "nope.edi",
                               "--po", str(d / "po.csv")])[0], 2)
        self.assertEqual(call(["match"])[0], 2)

    def test_folder_argument(self):
        d = sample_dir(self)
        asn_dir, rcv_dir = d.parent / "asn", d.parent / "rcv"
        asn_dir.mkdir(), rcv_dir.mkdir()
        for f in d.glob("asn_*.edi"):
            shutil.copy(f, asn_dir)
        for f in d.glob("rcv_*.edi"):
            shutil.copy(f, rcv_dir)
        base = call(match_args(d))
        code, out, _ = call(["match", "--asn", str(asn_dir), "--receipt", str(rcv_dir),
                             "--po", str(d / "po.csv"), "--uom", str(d / "uom.csv"),
                             "--today", "2026-12-10"])
        self.assertEqual((code, out), (base[0], base[1]))

    def test_samples_equal_generator(self):
        fresh = sample_dir(self)
        committed = Path(__file__).resolve().parent.parent / "samples"

        def norm(p):
            return p.read_bytes().replace(b"\r\n", b"\n")

        self.assertEqual(sorted(p.name for p in fresh.iterdir()),
                         sorted(p.name for p in committed.iterdir()))
        for p in fresh.iterdir():
            self.assertEqual(norm(p), norm(committed / p.name), p.name)

    def test_planted_match(self):
        d = sample_dir(self)
        code, out, _ = call(match_args(d, "--format", "json", "--out", str(d.parent / "o")))
        self.assertEqual(code, 1)
        planted = json.loads((d / "planted.json").read_text(encoding="utf-8"))
        want = {(p["rule"], p["severity"], p["po"], p["item"], p["lot"])
                for p in planted["findings"]}
        found = json.loads(out)["findings"]
        got = {(f["rule"], f["severity"], f["po"], f["item"], f["lot"]) for f in found}
        self.assertEqual(got, want)
        self.assertEqual(len(found), len(want))
        for po in planted["clean_pos"]:
            self.assertFalse([f for f in found if f["po"] == po])
        for name in ("findings.csv", "findings.json", "report.md"):
            self.assertTrue((d.parent / "o" / name).is_file())


if __name__ == "__main__":
    unittest.main()
