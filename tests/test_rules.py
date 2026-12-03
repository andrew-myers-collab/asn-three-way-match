import unittest
from datetime import date
from decimal import Decimal as D

from .helpers import L, asn, order, rcv, rules_of, run

PO = "PO-1"


def A(lines, sid="S1", day="20261201", po=PO):
    return asn(sid, day, po, lines)


def R(lines, rid="R1", day="20261203", po=PO):
    return rcv(rid, day, po, lines)


def rule_set(findings):
    return {f.rule for f in findings}


class RuleTests(unittest.TestCase):
    def test_mat001(self):
        f = run([order(PO, "B", 5)], [A([L("A", 5)])], [R([L("A", 5)])])
        self.assertEqual(rules_of(f), [("MAT001", "ERROR")])
        f = run([order("PO-OTHER", "A", 5)], [A([L("A", 5)])], [R([L("A", 5)])])
        self.assertIn("PO not in PO file", f[0].message)
        self.assertEqual(run([order(PO, "A", 5)], [A([L("A", 5)])], [R([L("A", 5)])]), [])

    def test_mat002(self):
        f = run([order(PO, "A", 5), order(PO, "B", 5)], [A([L("A", 5)])],
                [R([L("A", 5), L("B", 5)])])
        self.assertEqual(rules_of(f), [("MAT002", "ERROR")])
        self.assertEqual(f[0].item, "B")
        self.assertNotIn("MAT002", rule_set(run([order(PO, "A", 5)], [A([L("A", 5)])],
                                                 [R([L("A", 5)])])))

    def test_mat003(self):
        orders = [order(PO, "A", 5), order(PO, "B", 5)]
        f = run(orders, [A([L("A", 5), L("B", 5)])], [R([L("A", 5)])])
        self.assertEqual([(x.rule, x.item) for x in f], [("MAT003", "B")])
        # No 944 for the PO at all: MAT003 does not fire (MAT010 covers it).
        f = run(orders, [A([L("A", 5), L("B", 5)])], [])
        self.assertNotIn("MAT003", rule_set(f))

    def test_mat004_over(self):
        f = run([order(PO, "A", 5)], [A([L("A", 8)])], [R([L("A", 8)])])
        self.assertIn(("MAT004", "ERROR"), rules_of(f))
        self.assertNotIn("MAT004", rule_set(run([order(PO, "A", 8)], [A([L("A", 8)])],
                                                 [R([L("A", 8)])])))

    def test_mat004_short_warn(self):
        orders = [order(PO, "A", 10, due=date(2026, 12, 5))]
        f = run(orders, [A([L("A", 8)])], [R([L("A", 8)])])
        self.assertEqual(rules_of(f), [("MAT004", "WARN")])
        # Due date not passed: no finding.
        orders = [order(PO, "A", 10, due=date(2026, 12, 10))]
        self.assertEqual(run(orders, [A([L("A", 8)])], [R([L("A", 8)])]), [])

    def test_mat005_short(self):
        f = run([order(PO, "A", 10)], [A([L("A", 10)])], [R([L("A", 8)])])
        self.assertEqual(rules_of(f), [("MAT005", "ERROR")])
        self.assertIn("short", f[0].message)

    def test_mat005_over(self):
        f = run([order(PO, "A", 20)], [A([L("A", 10)])], [R([L("A", 12)])])
        self.assertEqual(rules_of(f), [("MAT005", "ERROR")])
        self.assertIn("over", f[0].message)

    def test_mat006(self):
        f = run([order(PO, "A", 12)], [A([L("A", 1, uom="DZ")])], [R([L("A", 1, uom="DZ")])])
        self.assertEqual(rules_of(f), [("MAT006", "ERROR")])
        f = run([order(PO, "A", 12)], [A([L("A", 1, uom="DZ")])], [R([L("A", 1, uom="DZ")])],
                factors={("A", "DZ"): D(12)})
        self.assertEqual(f, [])

    def test_mat007(self):
        f = run([order(PO, "A", 5)], [A([L("A", 5, "L1")])], [R([L("A", 5, "L2")])])
        self.assertIn(("MAT007", "L2"), [(x.rule, x.lot) for x in f])
        f = run([order(PO, "A", 5)], [A([L("A", 5, "L1")])], [R([L("A", 5, "L1")])])
        self.assertEqual(f, [])

    def test_mat008(self):
        s = [L("A", 3, "L1"), L("A", 2, "L2")]
        f = run([order(PO, "A", 5)], [A(s)], [R([L("A", 3, "L1"), L("A", 2)])])
        self.assertEqual([(x.rule, x.lot) for x in f], [("MAT008", "L2")])
        # Item not received at all: MAT008 stays silent (MAT003 covers it).
        f = run([order(PO, "A", 5), order(PO, "B", 1)], [A(s + [L("B", 1)])],
                [R([L("B", 1)])])
        self.assertNotIn("MAT008", rule_set(f))

    def test_mat009(self):
        s = [L("A", 6, "L1"), L("A", 4, "L2")]
        f = run([order(PO, "A", 10)], [A(s)], [R([L("A", 4, "L1"), L("A", 6, "L2")])])
        self.assertEqual([(x.rule, x.lot) for x in f], [("MAT009", "L1"), ("MAT009", "L2")])
        f = run([order(PO, "A", 10)], [A(s)], [R(s)])
        self.assertEqual(f, [])

    def test_mat010_error(self):
        f = run([order(PO, "A", 5)], [A([L("A", 5)], day="20261204")])
        self.assertEqual(rules_of(f), [("MAT010", "ERROR")])
        self.assertEqual(f[0].item, "")

    def test_mat010_in_transit_info(self):
        f = run([order(PO, "A", 5)], [A([L("A", 5)], day="20261205")])  # 5 days: not past
        self.assertEqual(rules_of(f), [("MAT010", "INFO")])
        self.assertIn("in transit", f[0].message)
        f = run([order(PO, "A", 5)], [A([L("A", 5)], day="20261201")], transit_days=10)
        self.assertEqual(rules_of(f), [("MAT010", "INFO")])

    def test_mat010_uses_latest_ship_date(self):
        a = [A([L("A", 3)], "S1", "20261201"), A([L("A", 2)], "S2", "20261208")]
        self.assertEqual(rules_of(run([order(PO, "A", 5)], a)), [("MAT010", "INFO")])

    def test_mat011_asn(self):
        a = [A([L("A", 3)], "S1"), A([L("A", 2)], "S1")]
        f = run([order(PO, "A", 5)], a, [R([L("A", 5)])])
        self.assertEqual(rules_of(f), [("MAT011", "ERROR")])
        a = [A([L("A", 3)], "S1"), A([L("A", 2)], "S2")]
        self.assertEqual(run([order(PO, "A", 5)], a, [R([L("A", 5)])]), [])

    def test_mat011_receipt(self):
        r = [R([L("A", 3)], "R1"), R([L("A", 2)], "R1")]
        f = run([order(PO, "A", 5)], [A([L("A", 5)])], r)
        self.assertEqual(rules_of(f), [("MAT011", "ERROR")])
        r = [R([L("A", 3)], "R1"), R([L("A", 2)], "R2")]
        self.assertEqual(run([order(PO, "A", 5)], [A([L("A", 5)])], r), [])

    def test_mat012(self):
        # Matches the 856, but the PO is exceeded.
        f = run([order(PO, "A", 5)], [A([L("A", 8)])], [R([L("A", 8)])])
        self.assertIn(("MAT012", "ERROR"), rules_of(f))
        f = run([order(PO, "A", 8)], [A([L("A", 8)])], [R([L("A", 8)])])
        self.assertEqual(f, [])

    def test_mat013(self):
        f = run([], [], [R([L("A", 5)])])
        self.assertIn(("MAT013", "WARN"), rules_of(f))
        f = run([order(PO, "A", 5)], [A([L("A", 5)])], [R([L("A", 5)])])
        self.assertNotIn("MAT013", rule_set(f))

    def test_two_asn_one_receipt_clean(self):
        orders = [order(PO, "A", 20), order(PO, "B", 5)]
        a = [A([L("A", 10)], "S1"), A([L("A", 10), L("B", 5)], "S2", "20261202")]
        r = [R([L("A", 20), L("B", 5)])]
        self.assertEqual(run(orders, a, r), [])

    def test_rule_skips_after_mat001(self):
        # Shipped but not ordered: MAT004 is skipped. Received differs: MAT005 still runs.
        f = run([order(PO, "B", 1)], [A([L("A", 10)])], [R([L("A", 8), L("B", 1)])])
        self.assertNotIn("MAT004", rule_set(f))
        self.assertIn("MAT001", rule_set(f))
        # MAT002 fires: MAT005 is skipped.
        f = run([order(PO, "A", 5), order(PO, "B", 5)], [A([L("A", 5)])],
                [R([L("A", 5), L("B", 9)])])
        self.assertEqual([x.rule for x in f if x.item == "B"], ["MAT002", "MAT012"])

    def test_sort_order(self):
        f = run([order("PO-2", "A", 5), order(PO, "B", 5), order(PO, "A", 5)],
                [A([L("B", 9), L("A", 9)], po=PO), A([L("A", 9)], "S2", po="PO-2")],
                [R([L("B", 9), L("A", 9)]), R([L("A", 9)], "R2", po="PO-2")])
        keys = [(x.po, x.item, x.lot, x.rule) for x in f]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(keys[0][:2], (PO, "A"))


if __name__ == "__main__":
    unittest.main()
