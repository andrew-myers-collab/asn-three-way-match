"""Read the PO file, the UoM factor file and file paths."""
import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from .errors import InputError
from .x12 import parse_text, to_dec


@dataclass
class OrderLine:
    po: str
    item: str
    qty: Decimal
    uom: str
    due: date


def read_file(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise InputError(f"cannot read {path}: {exc}") from None


def _read_csv(path, columns):
    text = read_file(path)
    reader = csv.DictReader(text.splitlines())
    names = [(n or "").strip() for n in (reader.fieldnames or [])]
    missing = [c for c in columns if c not in names]
    if missing:
        raise InputError(f"{path}: missing column(s): {', '.join(missing)}")
    return [{(k or "").strip(): (v or "").strip() for k, v in row.items()}
            for row in reader]


def read_po(path):
    cols = ["po_number", "line", "item", "qty_ordered", "uom", "due_date"]
    out = []
    for r in _read_csv(path, cols):
        uom = r["uom"].upper()
        if not uom:
            raise InputError(f"{path}: blank uom for PO {r['po_number']}")
        try:
            due = date.fromisoformat(r["due_date"])
        except ValueError:
            raise InputError(f"{path}: bad due_date {r['due_date']!r}") from None
        out.append(OrderLine(r["po_number"].upper(), r["item"].upper(),
                             to_dec(r["qty_ordered"], f"{path} qty_ordered"), uom, due))
    return out


def read_uom(path):
    """Return {(item, uom): base_per_uom}. EA is always 1."""
    factors = {}
    for r in _read_csv(path, ["item", "uom", "base_per_uom"]):
        f = to_dec(r["base_per_uom"], f"{path} base_per_uom")
        if f <= 0:
            raise InputError(f"{path}: base_per_uom must be above 0 for {r['item']}")
        factors[(r["item"].upper(), r["uom"].upper())] = f
    return factors


def expand(paths):
    """A path is a file or a folder. A folder gives all *.edi files, sorted by name."""
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            found = sorted(p.glob("*.edi"), key=lambda x: x.name)
            if not found:
                raise InputError(f"no .edi files in {p}")
            files += found
        elif p.is_file():
            files.append(p)
        else:
            raise InputError(f"cannot read {p}: not found")
    return files


def read_docs(paths, kind):
    docs = []
    for f in expand(paths):
        docs += parse_text(read_file(f), kind, f.name)
    return docs
