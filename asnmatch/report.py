"""Output formats: text, json, csv and Markdown."""
import csv
import io
import json
from collections import Counter

from .rules import RULE_NAMES

COLUMNS = ["rule", "severity", "po", "item", "lot", "ordered", "shipped", "received",
           "message"]


def fmt_qty(q):
    return "" if q is None else format(q.normalize(), "f")


def row(f):
    d = {c: getattr(f, c) for c in COLUMNS}
    for c in ("ordered", "shipped", "received"):
        d[c] = fmt_qty(d[c])
    return d


def counts(findings):
    by_rule = Counter(f.rule for f in findings)
    sev = Counter(f.severity for f in findings)
    return dict(sorted(by_rule.items())), sev["ERROR"], sev["WARN"], sev["INFO"]


def summary_line(findings):
    _, e, w, i = counts(findings)
    return f"{e} ERROR, {w} WARN, {i} INFO"


def text_line(f):
    head = f"{f.rule} {f.severity} PO {f.po}"
    if f.item:
        head += f" {f.item}"
    if f.lot:
        head += f" lot {f.lot}"
    return f"{head}: {f.message}"


def to_text(findings):
    lines = [text_line(f) for f in findings]
    by_rule = counts(findings)[0]
    if by_rule:
        lines += ["", f"{'Rule':<8}{'Name':<30}Count"]
        lines += [f"{r:<8}{RULE_NAMES[r]:<30}{n}" for r, n in by_rule.items()]
    lines += ["", summary_line(findings)]
    return "\n".join(lines)


def to_csv(findings):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    for f in findings:
        w.writerow(row(f))
    return buf.getvalue()


def to_json(findings, params=None):
    by_rule, e, w, i = counts(findings)
    doc = {
        "summary": {"errors": e, "warnings": w, "info": i, "by_rule": by_rule,
                    "parameters": params or {}},
        "findings": [{k: (v if v != "" or k in ("item", "lot") else None)
                      for k, v in row(f).items()} for f in findings],
    }
    return json.dumps(doc, indent=2) + "\n"


def _cell(text):
    return str(text).replace("|", "\\|")


def to_md(findings, params=None):
    by_rule = counts(findings)[0]
    out = ["# ASN three-way match report", ""]
    if params:
        out += [f"- {k}: {v}" for k, v in params.items()] + [""]
    out += [f"**{summary_line(findings)}**", ""]
    if by_rule:
        out += ["| Rule | Name | Count |", "| --- | --- | ---: |"]
        out += [f"| {r} | {RULE_NAMES[r]} | {n} |" for r, n in by_rule.items()] + [""]
        out += ["| Rule | Severity | PO | Item | Lot | Ordered | Shipped | Received | Message |",
                "| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |"]
        for f in findings:
            r = row(f)
            out.append("| " + " | ".join(_cell(r[c]) for c in COLUMNS) + " |")
    else:
        out.append("No findings.")
    return "\n".join(out) + "\n"
