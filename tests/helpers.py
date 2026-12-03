"""Helpers: build documents in memory and run the rules."""
from datetime import date
from decimal import Decimal as D

from asnmatch.inputs import OrderLine
from asnmatch.rules import match
from asnmatch.sample import build_856, build_944
from asnmatch.x12 import parse_text

TODAY = date(2026, 12, 10)


def order(po, item, qty, uom="EA", due=date(2026, 12, 20)):
    return OrderLine(po, item, D(str(qty)), uom, due)


def asn(sid, ship, po, lines):
    """lines: (item, lot, qty, uom). Returns the parsed 856 documents."""
    return parse_text(build_856(sid, ship, [(po, lines)]), "856", f"{sid}.edi")


def rcv(rid, day, po, lines):
    return parse_text(build_944(rid, day, po, lines), "944", f"{rid}.edi")


def run(orders=(), asns=(), rcvs=(), factors=None, **kw):
    kw.setdefault("today", TODAY)
    a = [d for x in asns for d in x]
    r = [d for x in rcvs for d in x]
    return match(list(orders), a, r, factors or {}, **kw)


def rules_of(findings):
    return [(f.rule, f.severity) for f in findings]


def L(item, qty, lot="", uom="EA"):
    return (item, lot, qty, uom)
