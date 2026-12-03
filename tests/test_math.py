import re
import unittest
from decimal import Decimal as D
from pathlib import Path

from asnmatch.rules import to_base, within
from asnmatch.x12 import parse_text
from asnmatch.sample import build_944

from .helpers import L, asn, order, rcv, run


class MathTests(unittest.TestCase):
    def test_decimal_no_float(self):
        text = build_944("R1", "20261201", "PO-1", [L("A", "0.1")])
        qty = parse_text(text, "944", "t.edi")[0].lines[0].qty
        self.assertIsInstance(qty, D)
        self.assertEqual(qty * 3, D("0.3"))  # float would give 0.30000000000000004
        src = Path(__file__).resolve().parent.parent / "asnmatch"
        for f in src.glob("*.py"):
            self.assertNotRegex(f.read_text(encoding="utf-8"), r"float\(", f.name)

    def test_uom_conversion(self):
        self.assertEqual(to_base(D("5"), "X", "CS", {("X", "CS"): D("12")}), D("60"))
        self.assertEqual(to_base(D("5"), "X", "EA", {}), D("5"))
        self.assertIsNone(to_base(D("5"), "X", "CS", {}))

    def test_tolerance_abs(self):
        self.assertTrue(within(D(10), D(12), tol_abs=D(2)))
        self.assertFalse(within(D(10), D(13), tol_abs=D(2)))
        f = run([order("PO-1", "A", 10)], [asn("S", "20261201", "PO-1", [L("A", 12)])],
                [rcv("R", "20261203", "PO-1", [L("A", 12)])], tol_abs=D(2))
        self.assertEqual(f, [])

    def test_tolerance_pct(self):
        self.assertTrue(within(D(100), D(98), tol_pct=D("0.02")))
        self.assertFalse(within(D(100), D(97), tol_pct=D("0.02")))
        f = run([], [asn("S", "20261201", "PO-1", [L("A", 99)])],
                [rcv("R", "20261203", "PO-1", [L("A", 100)])], tol_pct=D("0.02"))
        self.assertNotIn("MAT005", [x.rule for x in f])

    def test_tolerance_zero_exact(self):
        self.assertTrue(within(D(10), D(10)))
        self.assertFalse(within(D(10), D("10.0001")))


if __name__ == "__main__":
    unittest.main()
