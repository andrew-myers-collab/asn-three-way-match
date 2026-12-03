"""Build X12 text and the fixed synthetic sample data set. No randomness."""
import json
from pathlib import Path


def isa(ctrl="000000001"):
    s = ("ISA*00*          *00*          *ZZ*DEMOSENDER     *ZZ*DEMORECEIVER   "
         f"*261201*0900*U*00401*{ctrl}*0*T*>~")
    assert len(s) == 106  # the reader takes the segment terminator from character 106
    return s


def _wrap(code, group, segs, ctrl):
    body = [f"ST*{code}*0001"] + segs
    body.append(f"SE*{len(body) + 1}*0001")
    return "\n".join([isa(ctrl), f"GS*{group}*DEMOSENDER*DEMORECEIVER*20261201*0900*1*X*004010"]
                     + [s + "~" for s in body] + ["GE*1*1~", f"IEA*1*{ctrl}~"]) + "\n"


def build_856(shipment_id, ship_date, pos, ctrl="000000001"):
    """pos: list of (po, [(item, lot, qty, uom)]). ship_date: CCYYMMDD."""
    segs = [f"BSN*00*{shipment_id}*{ship_date}*0900", "HL*1**S"]
    n = 1
    for po, lines in pos:
        n += 1
        segs += [f"HL*{n}*1*O", f"PRF*{po}"]
        for item, lot, qty, uom in lines:
            n += 1
            lin = f"LIN**VN*{item}" + (f"*LT*{lot}" if lot else "")
            segs += [f"HL*{n}*{n - 1}*I", lin, f"SN1**{qty}*{uom}"]
    return _wrap("856", "SH", segs, ctrl)


def build_944(receipt_id, rcv_date, po, lines, ctrl="000000001"):
    """lines: list of (item, lot, qty, uom). rcv_date: CCYYMMDD."""
    segs = [f"W17*F*{rcv_date}*{receipt_id}*{po}"]
    for item, lot, qty, uom in lines:
        segs.append(f"W07*{qty}*{uom}**VN*{item}")
        if lot:
            segs.append(f"N9*LT*{lot}")
    return _wrap("944", "RE", segs, ctrl)


P = "PO-DEMO-"
K = "DEMO-SKU-"

PO_ROWS = [  # po, line, item, qty, uom, due
    (3001, 1, "A", 24, "EA", "2026-12-05"), (3001, 2, "B", 60, "EA", "2026-12-05"),
    (3002, 1, "C1", 100, "EA", "2026-12-20"), (3002, 2, "C2", 100, "EA", "2026-12-20"),
    (3002, 3, "C3", 20, "EA", "2026-12-20"), (3002, 4, "C4", 10, "EA", "2026-12-20"),
    (3003, 1, "D1", 20, "EA", "2026-12-20"), (3003, 2, "D2", 50, "EA", "2026-12-05"),
    (3004, 1, "E1", 10, "EA", "2026-12-20"), (3004, 2, "E2", 10, "EA", "2026-12-20"),
    (3004, 3, "E3", 10, "EA", "2026-12-20"),
    (3005, 1, "F1", 12, "EA", "2026-12-20"), (3005, 2, "F2", 8, "EA", "2026-12-20"),
    (3006, 1, "G1", 10, "EA", "2026-12-20"), (3006, 2, "G2", 4, "EA", "2026-12-20"),
    (3007, 1, "H1", 10, "EA", "2026-12-20"), (3007, 2, "H2", 3, "EA", "2026-12-20"),
    (3008, 1, "J1", 20, "EA", "2026-12-20"), (3008, 2, "J2", 20, "EA", "2026-12-20"),
    (3008, 3, "J3", 5, "EA", "2026-12-20"),
]

UOM_ROWS = [("DEMO-SKU-B", "CS", 12)]


def _l(item, qty, lot="", uom="EA"):
    return (K + item, lot, qty, uom)


def documents():
    """Return {file name: text} for the ASN and receipt files."""
    p = lambda n: P + str(n)
    f = {}
    f["asn_001.edi"] = build_856("SHP-DEMO-2001", "20261201", [(p(3001), [
        _l("A", 24, "LOT-01"), _l("B", 5, uom="CS")])])
    f["rcv_001.edi"] = build_944("RCV-DEMO-4001", "20261203", p(3001), [
        _l("A", 24, "LOT-01"), _l("B", 5, uom="CS")])
    f["asn_002.edi"] = build_856("SHP-DEMO-2002", "20261201", [(p(3002), [
        _l("C1", 100), _l("C2", 50), _l("C3", 20), _l("C5", 5)])])
    f["rcv_002.edi"] = build_944("RCV-DEMO-4002", "20261203", p(3002), [
        _l("C1", 90), _l("C2", 60), _l("C4", 10), _l("C5", 5)])
    f["asn_003.edi"] = build_856("SHP-DEMO-2003", "20261201", [(p(3003), [
        _l("D1", 30), _l("D2", 40)])])
    f["rcv_003.edi"] = build_944("RCV-DEMO-4003", "20261203", p(3003), [
        _l("D1", 30), _l("D2", 40)])
    f["asn_004.edi"] = build_856("SHP-DEMO-2004", "20261201", [(p(3004), [
        _l("E1", 6, "LOT-E1A"), _l("E1", 4),
        _l("E2", 6, "LOT-E2A"), _l("E2", 4, "LOT-E2B"),
        _l("E3", 6, "LOT-E3A"), _l("E3", 4, "LOT-E3B")])])
    f["rcv_004.edi"] = build_944("RCV-DEMO-4004", "20261203", p(3004), [
        _l("E1", 6, "LOT-E1A"), _l("E1", 4, "LOT-E1B"),
        _l("E2", 6, "LOT-E2A"), _l("E2", 4),
        _l("E3", 4, "LOT-E3A"), _l("E3", 6, "LOT-E3B")])
    f["asn_005.edi"] = build_856("SHP-DEMO-2005", "20261201", [(p(3005), [
        _l("F1", 1, uom="DZ"), _l("F2", 8)])])
    f["rcv_005.edi"] = build_944("RCV-DEMO-4005", "20261203", p(3005), [
        _l("F1", 1, uom="DZ"), _l("F2", 8)])
    f["asn_006.edi"] = build_856("SHP-DEMO-2006", "20261201", [(p(3006), [
        _l("G1", 10), _l("G2", 4)])])
    f["asn_007.edi"] = build_856("SHP-DEMO-2007", "20261208", [(p(3007), [
        _l("H1", 10), _l("H2", 3)])])
    f["asn_008a.edi"] = build_856("SHP-DEMO-2008", "20261201", [(p(3008), [
        _l("J1", 10), _l("J2", 20)])])
    f["asn_008b.edi"] = build_856("SHP-DEMO-2009", "20261202", [(p(3008), [
        _l("J1", 10), _l("J3", 5)])])
    f["rcv_008.edi"] = build_944("RCV-DEMO-4008", "20261204", p(3008), [
        _l("J1", 20), _l("J2", 20), _l("J3", 5)])
    # Two files with the same receipt id, for a PO that has no 856.
    f["rcv_009.edi"] = build_944("RCV-DEMO-4099", "20261204", p(3099), [_l("P1", 3)])
    f["rcv_010.edi"] = build_944("RCV-DEMO-4099", "20261204", p(3099), [_l("P1", 2)])
    return f


def _planted(rule, sev, po, item, lot, defect):
    return {"rule": rule, "severity": sev, "po": P + str(po),
            "item": (K + item) if item else "", "lot": lot, "defect": defect}


PLANTED = [
    _planted("MAT005", "ERROR", 3002, "C1", "", "short receipt"),
    _planted("MAT005", "ERROR", 3002, "C2", "", "over receipt"),
    _planted("MAT001", "ERROR", 3002, "C5", "", "item shipped but not on PO"),
    _planted("MAT002", "ERROR", 3002, "C4", "", "item received but not shipped"),
    _planted("MAT003", "ERROR", 3002, "C3", "", "item shipped but not received"),
    _planted("MAT004", "ERROR", 3003, "D1", "", "shipped over PO quantity"),
    _planted("MAT012", "ERROR", 3003, "D1", "", "received over PO quantity (matches 856)"),
    _planted("MAT004", "WARN", 3003, "D2", "", "shipped under PO, due date passed"),
    _planted("MAT007", "ERROR", 3004, "E1", "LOT-E1B", "lot received but not shipped"),
    _planted("MAT008", "ERROR", 3004, "E2", "LOT-E2B", "lot shipped but not received"),
    _planted("MAT009", "ERROR", 3004, "E3", "LOT-E3A", "lot quantity swapped"),
    _planted("MAT009", "ERROR", 3004, "E3", "LOT-E3B", "lot quantity swapped"),
    _planted("MAT006", "ERROR", 3005, "F1", "", "unknown UoM DZ"),
    _planted("MAT010", "ERROR", 3006, "", "", "ASN with no receipt past transit"),
    _planted("MAT010", "INFO", 3007, "", "", "ASN with no receipt, in transit"),
    _planted("MAT011", "ERROR", 3099, "", "", "duplicate receipt id"),
    _planted("MAT013", "WARN", 3099, "", "", "receipt for a PO with no ASN"),
    _planted("MAT002", "ERROR", 3099, "P1", "", "receipt for a PO with no ASN"),
]


def generate(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lines = ["po_number,line,item,qty_ordered,uom,due_date"]
    lines += [f"{P}{n},{ln},{K}{i},{q},{u},{d}" for n, ln, i, q, u, d in PO_ROWS]
    (out / "po.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    u = ["item,uom,base_per_uom"] + [f"{i},{m},{x}" for i, m, x in UOM_ROWS]
    (out / "uom.csv").write_text("\n".join(u) + "\n", encoding="utf-8")
    docs = documents()
    for name, text in docs.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    planted = {"today": "2026-12-10", "clean_pos": [P + "3001", P + "3008"],
               "findings": PLANTED}
    (out / "planted.json").write_text(json.dumps(planted, indent=2) + "\n", encoding="utf-8")
    return len(docs) + 3
