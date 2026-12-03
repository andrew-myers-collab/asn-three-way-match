"""The 13 match rules."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

ZERO = Decimal(0)

RULE_NAMES = {
    "MAT001": "Shipped, not ordered",
    "MAT002": "Received, not shipped",
    "MAT003": "Shipped, not received",
    "MAT004": "Shipped vs ordered",
    "MAT005": "Received vs shipped",
    "MAT006": "Unknown UoM factor",
    "MAT007": "Lot received, not shipped",
    "MAT008": "Lot shipped, not received",
    "MAT009": "Lot quantity differs",
    "MAT010": "No receipt for ship notice",
    "MAT011": "Duplicate document id",
    "MAT012": "Over-received vs PO",
    "MAT013": "Receipt without ship notice",
}


@dataclass
class Finding:
    rule: str
    severity: str
    po: str
    item: str
    lot: str
    ordered: Decimal
    shipped: Decimal
    received: Decimal
    message: str


def within(a, b, tol_abs=ZERO, tol_pct=ZERO):
    """True when the difference is inside the tolerance."""
    d = abs(a - b)
    return d <= tol_abs or d <= tol_pct * max(a, b)


def to_base(qty, item, uom, factors):
    """Quantity in base units, or None when the UoM factor is unknown."""
    if uom == "EA":
        return qty
    f = factors.get((item, uom))
    return None if f is None else qty * f


class Side:
    """Quantities of one source (PO, 856 or 944), keyed by (po, item)."""

    def __init__(self, name, factors):
        self.name, self.factors = name, factors
        self.sums = defaultdict(Decimal)
        self.lot_sums = defaultdict(Decimal)
        self.seen = set()
        self.excluded = set()
        self.lots = defaultdict(set)  # key -> non-blank lots seen
        self.bad = defaultdict(set)   # key -> {"856 DZ"}

    def add(self, po, item, lot, qty, uom):
        key = (po, item)
        self.seen.add(key)
        if lot:
            self.lots[key].add(lot)
        q = to_base(qty, item, uom, self.factors)
        if q is None:
            self.excluded.add(key)
            self.bad[key].add(f"{self.name} {uom}")
        else:
            self.sums[key] += q
            self.lot_sums[(po, item, lot)] += q

    def ok(self, key):
        return key in self.seen and key not in self.excluded

    def qty(self, key):
        return self.sums[key] if self.ok(key) else None


def match(orders, asn_docs, rcv_docs, factors, today, tol_pct=ZERO, tol_abs=ZERO,
          transit_days=5):
    O, S, R = Side("PO", factors), Side("856", factors), Side("944", factors)
    due = {}
    for o in orders:
        O.add(o.po, o.item, "", o.qty, o.uom)
        due[(o.po, o.item)] = min(o.due, due.get((o.po, o.item), o.due))
    for d in asn_docs:
        for ln in d.lines:
            S.add(ln.po, ln.item, ln.lot, ln.qty, ln.uom)
    for d in rcv_docs:
        for ln in d.lines:
            R.add(ln.po, ln.item, ln.lot, ln.qty, ln.uom)

    asn_pos = {ln.po for d in asn_docs for ln in d.lines}
    rcv_pos = {d.po for d in rcv_docs}
    order_pos = {k[0] for k in O.seen}
    out = []

    def add(rule, sev, po, item, msg, lot="", o=None, s=None, r=None):
        out.append(Finding(rule, sev, po, item, lot, o, s, r, msg))

    def differs(a, b):
        return not within(a, b, tol_abs, tol_pct)

    for key in sorted(O.seen | S.seen | R.seen):
        po, item = key
        o, s, r = O.qty(key), S.qty(key), R.qty(key)

        bad = sorted(O.bad[key] | S.bad[key] | R.bad[key])
        if bad:
            add("MAT006", "ERROR", po, item,
                f"no UoM factor for {', '.join(bad)}; rows excluded from quantity rules",
                o=o, s=s, r=r)
        m001 = key in S.seen and key not in O.seen
        if m001:
            why = "PO not in PO file" if po not in order_pos else "item not on PO"
            add("MAT001", "ERROR", po, item, f"shipped but not ordered ({why})", s=s, r=r)
        m002 = key in R.seen and key not in S.seen
        if m002:
            add("MAT002", "ERROR", po, item, "received but not shipped on any 856 for this PO",
                o=o, r=r)
        if key in S.seen and key not in R.seen and po in rcv_pos:
            add("MAT003", "ERROR", po, item,
                "shipped but not received (the PO has a 944 without this item)", o=o, s=s)
        if not m001 and S.ok(key) and O.ok(key) and differs(s, o):
            if s > o:
                add("MAT004", "ERROR", po, item, f"over-shipped: shipped {s} vs ordered {o}",
                    o=o, s=s, r=r)
            elif due.get(key) and due[key] < today:
                add("MAT004", "WARN", po, item,
                    f"short shipment: shipped {s} vs ordered {o}, due {due[key]}",
                    o=o, s=s, r=r)
        if not m002 and S.ok(key) and R.ok(key) and differs(r, s):
            way = "short" if r < s else "over"
            add("MAT005", "ERROR", po, item, f"received {way}: received {r} vs shipped {s}",
                o=o, s=s, r=r)
        if R.ok(key) and O.ok(key) and r > o and differs(r, o):
            add("MAT012", "ERROR", po, item, f"over-received: received {r} vs ordered {o}",
                o=o, s=s, r=r)

        sl, rl = S.lots[key], R.lots[key]
        for lot in sorted(rl - sl):
            add("MAT007", "ERROR", po, item, "lot received but not on any 856 line", lot=lot,
                r=R.lot_sums.get((po, item, lot)))
        if key in R.seen:
            for lot in sorted(sl - rl):
                add("MAT008", "ERROR", po, item, "lot shipped but not received", lot=lot,
                    s=S.lot_sums.get((po, item, lot)))
        for lot in sorted(sl & rl):
            if S.ok(key) and R.ok(key):
                ls, lr = S.lot_sums[(po, item, lot)], R.lot_sums[(po, item, lot)]
                if differs(ls, lr):
                    add("MAT009", "ERROR", po, item,
                        f"lot quantity differs: shipped {ls} vs received {lr}", lot=lot,
                        s=ls, r=lr)

    # Per-document rules.
    ship_date = {}
    for d in asn_docs:
        for po in {ln.po for ln in d.lines}:
            ship_date[po] = max(d.date, ship_date.get(po, d.date))
    for po in sorted(set(ship_date) - rcv_pos):
        sd = ship_date[po]
        if today > sd + timedelta(days=transit_days):
            add("MAT010", "ERROR", po, "",
                f"no 944 posted; shipped {sd}, more than {transit_days} transit days before {today}")
        else:
            add("MAT010", "INFO", po, "", f"in transit: shipped {sd}, no 944 yet")
    for docs in (asn_docs, rcv_docs):
        by_id = defaultdict(list)
        for d in docs:
            by_id[d.id].append(d)
        for did, ds in sorted(by_id.items()):
            if len(ds) > 1:
                label = "shipment" if ds[0].kind == "856" else "receipt"
                add("MAT011", "ERROR", ds[0].po, "",
                    f"{label} id {did} appears in {len(ds)} {ds[0].kind} documents: "
                    + ", ".join(d.file for d in ds))
    for po in sorted(rcv_pos - asn_pos):
        add("MAT013", "WARN", po, "", "944 received for a PO with no 856")

    out.sort(key=lambda f: (f.po, f.item, f.lot, f.rule))
    return out
