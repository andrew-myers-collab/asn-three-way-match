"""Small X12 reader for the synthetic 4010-style 856 and 944 layouts.

It reads only segment names and element positions. It does not validate envelopes.
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from .errors import InputError


@dataclass
class Line:
    po: str
    item: str
    lot: str
    qty: Decimal
    uom: str


@dataclass
class Doc:
    kind: str  # "856" or "944"
    id: str
    date: date
    file: str
    lines: list = field(default_factory=list)
    po: str = ""  # 944: the PO. 856: the first PO seen.


def to_dec(text, what):
    """Parse a number as Decimal. Reject blank, NaN and infinity."""
    try:
        value = Decimal(str(text).strip())
    except InvalidOperation:
        raise InputError(f"bad number in {what}: {str(text)!r}") from None
    if not value.is_finite():
        raise InputError(f"bad number in {what}: {str(text)!r}")
    return value


def parse_ymd(text, what):
    text = text.strip()
    try:
        if len(text) != 8 or not text.isdigit():
            raise ValueError
        return date(int(text[:4]), int(text[4:6]), int(text[6:]))
    except ValueError:
        raise InputError(f"bad date in {what}: {text!r} (expected CCYYMMDD)") from None


def _segments(text, name):
    t = text.lstrip("﻿ \t\r\n")
    if not t.startswith("ISA") or len(t) < 106:
        raise InputError(f"{name}: no ISA header")
    sep, term = t[3], t[105]  # element separator, segment terminator
    parts = [s.strip() for s in t.split(term)]
    return [s.split(sep) for s in parts if s]


def _get(el, i):
    return el[i] if i < len(el) else ""


def _key(text):
    return text.strip().upper()


def parse_text(text, kind, name="<text>"):
    """Return a list of Doc objects found in one file's text."""
    segs = _segments(text, name)
    if kind == "856":
        return _parse_856(segs, name)
    if kind == "944":
        return _parse_944(segs, name)
    raise ValueError(kind)


def _parse_856(segs, name):
    docs, doc, po, item, lot = [], None, None, None, ""
    for el in segs:
        tag = el[0]
        if tag == "BSN":
            sid = _get(el, 2).strip()
            if not sid:
                raise InputError(f"{name}: BSN02 shipment id is blank")
            doc = Doc("856", sid, parse_ymd(_get(el, 3), f"{name} BSN03"), name)
            docs.append(doc)
            po, item, lot = None, None, ""
        elif tag == "PRF":
            po = _key(_get(el, 1))
            if doc is not None and not doc.po:
                doc.po = po
        elif tag == "LIN":
            item = _key(_get(el, 3)) if _get(el, 2).strip().upper() == "VN" else None
            lot = _get(el, 5).strip() if _get(el, 4).strip().upper() == "LT" else ""
        elif tag == "SN1":
            if doc is None or not po or not item:
                raise InputError(f"{name}: SN1 without BSN, PRF or LIN item")
            qty = to_dec(_get(el, 2), f"{name} SN102")
            doc.lines.append(Line(po, item, lot, qty, _key(_get(el, 3))))
            item, lot = None, ""
    return docs


def _parse_944(segs, name):
    docs, doc, last = [], None, None
    for el in segs:
        tag = el[0]
        if tag == "W17":
            rid = _get(el, 3).strip()
            if not rid:
                raise InputError(f"{name}: W1703 receipt id is blank")
            doc = Doc("944", rid, parse_ymd(_get(el, 2), f"{name} W1702"), name,
                      po=_key(_get(el, 4)))
            docs.append(doc)
            last = None
        elif tag == "W07":
            if doc is None or _get(el, 4).strip().upper() != "VN":
                raise InputError(f"{name}: W07 without W17 or without VN item")
            qty = to_dec(_get(el, 1), f"{name} W0701")
            last = Line(doc.po, _key(_get(el, 5)), "", qty, _key(_get(el, 2)))
            doc.lines.append(last)
        elif tag == "N9":
            if last is not None and _get(el, 1).strip().upper() == "LT":
                last.lot = _get(el, 2).strip()
            last = None
        else:
            last = None
    return docs
