import unittest
from decimal import Decimal

from asnmatch.errors import InputError
from asnmatch.sample import build_856, build_944
from asnmatch.x12 import parse_text

from .helpers import L


class ParserTests(unittest.TestCase):
    def test_separators_from_isa(self):
        isa = build_944("R1", "20261201", "PO-1", [L("X", 1)]).split("\n")[0]
        # Swap the element separator to "|" and the terminator to "!" in the whole file.
        text = build_944("R1", "20261201", "PO-1", [L("X", 1)])
        text = text.replace("*", "|").replace("~", "!")
        docs = parse_text(text, "944", "t.edi")
        self.assertEqual(len(isa), 106)
        self.assertEqual(docs[0].id, "R1")
        self.assertEqual(docs[0].lines[0].item, "X")

    def test_856_levels_inherit_prf(self):
        text = build_856("S1", "20261201", [("po-1", [L("a", 1), L("b", 2)]),
                                             ("PO-2", [L("c", 3)])])
        lines = parse_text(text, "856", "t.edi")[0].lines
        self.assertEqual([(x.po, x.item) for x in lines],
                         [("PO-1", "A"), ("PO-1", "B"), ("PO-2", "C")])

    def test_856_lot_from_lin(self):
        text = build_856("S1", "20261201", [("PO-1", [L("A", 1, "LOT-9"), L("B", 2)])])
        lines = parse_text(text, "856", "t.edi")[0].lines
        self.assertEqual([x.lot for x in lines], ["LOT-9", ""])

    def test_944_lot_from_n9(self):
        text = build_944("R1", "20261201", "PO-1", [L("A", 4, " LOT-7 ")])
        line = parse_text(text, "944", "t.edi")[0].lines[0]
        self.assertEqual((line.lot, line.qty, line.uom), ("LOT-7", Decimal("4"), "EA"))

    def test_944_without_lot(self):
        text = build_944("R1", "20261201", "PO-1", [L("A", 4), L("B", 5, "LOT-1")])
        lines = parse_text(text, "944", "t.edi")[0].lines
        self.assertEqual([x.lot for x in lines], ["", "LOT-1"])

    def test_no_isa_exit_2(self):
        with self.assertRaises(InputError):
            parse_text("ST*856*0001~", "856", "bad.edi")


if __name__ == "__main__":
    unittest.main()
