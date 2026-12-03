"""Command line: match, generate-sample, demo."""
import argparse
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

from . import report, sample
from .errors import InputError
from .inputs import read_docs, read_po, read_uom
from .rules import match
from .x12 import to_dec


class Parser(argparse.ArgumentParser):
    def error(self, message):
        print(f"error: {message}", file=sys.stderr)
        sys.exit(2)


def _dec(text):
    try:
        return to_dec(text, "option")
    except InputError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def _day(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"bad date {text!r} (expected YYYY-MM-DD)") from None


def build_parser():
    p = Parser(prog="asnmatch", description="Match 856 ship notices, 944 receipts and POs.")
    sub = p.add_subparsers(dest="command", required=True)
    m = sub.add_parser("match", help="match 856, 944 and PO data")
    m.add_argument("--asn", nargs="+", required=True, metavar="PATH")
    m.add_argument("--receipt", nargs="+", required=True, metavar="PATH")
    m.add_argument("--po", required=True, metavar="FILE")
    m.add_argument("--uom", metavar="FILE")
    m.add_argument("--tol-pct", type=_dec, default=Decimal(0),
                   help="fraction of the larger quantity, 0.02 = 2 percent (default 0)")
    m.add_argument("--tol-abs", type=_dec, default=Decimal(0),
                   help="absolute tolerance in base units (default 0)")
    m.add_argument("--transit-days", type=int, default=5)
    m.add_argument("--today", type=_day, default=None, metavar="YYYY-MM-DD")
    m.add_argument("--format", choices=["text", "json", "csv", "md"], default="text")
    m.add_argument("--out", metavar="DIR", help="also write findings.csv, findings.json, report.md")
    g = sub.add_parser("generate-sample", help="write the synthetic sample files")
    g.add_argument("--out", required=True, metavar="DIR")
    sub.add_parser("demo", help="generate the sample and match it")
    return p


def run_match(asn, receipt, po, uom=None, tol_pct=Decimal(0), tol_abs=Decimal(0),
              transit_days=5, today=None, fmt="text", out=None):
    today = today or date.today()
    orders = read_po(po)
    factors = read_uom(uom) if uom else {}
    findings = match(orders, read_docs(asn, "856"), read_docs(receipt, "944"), factors,
                     today, tol_pct, tol_abs, transit_days)
    params = {"today": str(today), "tol_pct": str(tol_pct), "tol_abs": str(tol_abs),
              "transit_days": transit_days, "po_file": str(po)}
    outputs = {"csv": report.to_csv(findings), "json": report.to_json(findings, params),
               "md": report.to_md(findings, params), "text": report.to_text(findings)}
    print(outputs[fmt], end="" if fmt != "text" else "\n")
    if out:
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        names = {"csv": "findings.csv", "json": "findings.json", "md": "report.md"}
        written = []
        for k, name in names.items():
            (out / name).write_text(outputs[k], encoding="utf-8", newline="\n")
            written.append(str(out / name))
        if fmt == "text":
            print("\nFiles written:")
            for w in written:
                print(f"  {w}")
    return 1 if any(f.severity == "ERROR" for f in findings) else 0


def demo():
    out = Path("demo_out")
    data = out / "data"
    sample.generate(data)
    return run_match(sorted(data.glob("asn_*.edi")), sorted(data.glob("rcv_*.edi")),
                     data / "po.csv", data / "uom.csv", today=date(2026, 12, 10), out=out)


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "match":
            return run_match(args.asn, args.receipt, args.po, args.uom, args.tol_pct,
                             args.tol_abs, args.transit_days, args.today, args.format,
                             args.out)
        if args.command == "generate-sample":
            n = sample.generate(args.out)
            print(f"wrote {n} files to {args.out}")
            return 0
        return demo()
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
