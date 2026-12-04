# asn-three-way-match

[![ci](https://github.com/andrew-myers-collab/asn-three-way-match/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/asn-three-way-match/actions/workflows/ci.yml)

A supplier ship notice (X12 856), the receipt posted by the warehouse (X12 944), and the purchase order (PO) should agree on item, quantity, and lot. This tool matches the three by PO number and reports each difference with a rule ID (`MAT001` to `MAT013`). It also finds shipments that were announced but not received after the expected transit time. Python 3, standard library only.

## Quick start

```
python -m asnmatch demo
```

The demo writes synthetic files to `demo_out/data`, matches them with `--today 2026-12-10`, prints the findings, and writes `findings.csv`, `findings.json` and `report.md` to `demo_out`. It exits with code 1 by design, because the sample data contains planted defects.

The synthetic input files (856, 944, `po.csv`, `uom.csv`, `planted.json`) are kept in `samples/`. Try them directly:

```
python -m asnmatch match --asn samples/asn_001.edi samples/asn_002.edi --receipt samples/rcv_001.edi --po samples/po.csv --uom samples/uom.csv
```

Match your own files:

```
python -m asnmatch match --asn asn_folder --receipt rcv_folder --po po.csv --uom uom.csv --format csv
python -m asnmatch generate-sample --out sample_dir
python -m unittest discover -s tests -t .
```

`match` options: `--tol-pct` (default 0), `--tol-abs` (default 0), `--transit-days` (default 5), `--today YYYY-MM-DD`, `--format text|json|csv|md`, `--out DIR`. A PATH is a file, or a folder (all `*.edi` files, sorted by name).

Exit codes: 0 = no ERROR finding. 1 = at least one ERROR. 2 = usage error, unreadable file, an X12 file with no ISA header, a missing CSV column, or a bad number. Errors go to stderr as `error: <text>`.

## Sample output

Real output of `python -m asnmatch demo`:

```
MAT005 ERROR PO PO-DEMO-3002 DEMO-SKU-C1: received short: received 90 vs shipped 100
MAT005 ERROR PO PO-DEMO-3002 DEMO-SKU-C2: received over: received 60 vs shipped 50
MAT003 ERROR PO PO-DEMO-3002 DEMO-SKU-C3: shipped but not received (the PO has a 944 without this item)
MAT002 ERROR PO PO-DEMO-3002 DEMO-SKU-C4: received but not shipped on any 856 for this PO
MAT001 ERROR PO PO-DEMO-3002 DEMO-SKU-C5: shipped but not ordered (item not on PO)
MAT004 ERROR PO PO-DEMO-3003 DEMO-SKU-D1: over-shipped: shipped 30 vs ordered 20
MAT012 ERROR PO PO-DEMO-3003 DEMO-SKU-D1: over-received: received 30 vs ordered 20
MAT004 WARN PO PO-DEMO-3003 DEMO-SKU-D2: short shipment: shipped 40 vs ordered 50, due 2026-12-05
MAT007 ERROR PO PO-DEMO-3004 DEMO-SKU-E1 lot LOT-E1B: lot received but not on any 856 line
MAT008 ERROR PO PO-DEMO-3004 DEMO-SKU-E2 lot LOT-E2B: lot shipped but not received
MAT009 ERROR PO PO-DEMO-3004 DEMO-SKU-E3 lot LOT-E3A: lot quantity differs: shipped 6 vs received 4
MAT009 ERROR PO PO-DEMO-3004 DEMO-SKU-E3 lot LOT-E3B: lot quantity differs: shipped 4 vs received 6
MAT006 ERROR PO PO-DEMO-3005 DEMO-SKU-F1: no UoM factor for 856 DZ, 944 DZ; rows excluded from quantity rules
MAT010 ERROR PO PO-DEMO-3006: no 944 posted; shipped 2026-12-01, more than 5 transit days before 2026-12-10
MAT010 INFO PO PO-DEMO-3007: in transit: shipped 2026-12-08, no 944 yet
MAT011 ERROR PO PO-DEMO-3099: receipt id RCV-DEMO-4099 appears in 2 944 documents: rcv_009.edi, rcv_010.edi
MAT013 WARN PO PO-DEMO-3099: 944 received for a PO with no 856
MAT002 ERROR PO PO-DEMO-3099 DEMO-SKU-P1: received but not shipped on any 856 for this PO

Rule    Name                          Count
MAT001  Shipped, not ordered          1
MAT002  Received, not shipped         2
MAT003  Shipped, not received         1
MAT004  Shipped vs ordered            2
MAT005  Received vs shipped           2
MAT006  Unknown UoM factor            1
MAT007  Lot received, not shipped     1
MAT008  Lot shipped, not received     1
MAT009  Lot quantity differs          2
MAT010  No receipt for ship notice    2
MAT011  Duplicate document id         1
MAT012  Over-received vs PO           1
MAT013  Receipt without ship notice   1

15 ERROR, 2 WARN, 1 INFO

Files written:
  demo_out\findings.csv
  demo_out\findings.json
  demo_out\report.md
```

`PO-DEMO-3001` (includes a `CS` to `EA` conversion) and `PO-DEMO-3008` (two 856 files, one 944) produce no finding.

## File layouts

The layouts are synthetic 4010-style layouts. The tool does not validate X12 envelopes (ISA/GS/ST/SE/GE/IEA). Use a separate validator for that. It does not follow any trading partner guide. The tool reads only the segment names and element positions below. The current X12 release was not checked at build time.

The element separator is ISA character 4. The segment terminator is ISA character 106. Whitespace and newlines around segments are ignored.

**856 ship notice**
- `BSN02` shipment id, `BSN03` ship date `CCYYMMDD`.
- `PRF01` PO number (in an `O` level). Each `I` level inherits the last PRF seen.
- `LIN03` item when `LIN02 = VN`. Optional `LIN04 = LT` with `LIN05` lot.
- `SN102` quantity, `SN103` UoM.

```
PRF*PO-DEMO-3001~
LIN**VN*DEMO-SKU-A*LT*LOT-01~
SN1**10*EA~
```

**944 receipt advice**
- `W1702` receipt date, `W1703` receipt id, `W1704` PO number.
- `W07`: `W0701` quantity, `W0702` UoM, `W0704 = VN` with `W0705` item. An optional `N9*LT*<lot>` follows.

```
W17*F*20261201*RCV-DEMO-4001*PO-DEMO-3001~
W07*10*EA**VN*DEMO-SKU-A~
N9*LT*LOT-01~
```

**po.csv**: `po_number, line, item, qty_ordered, uom, due_date`, for example `PO-DEMO-3001,1,DEMO-SKU-A,24,EA,2026-12-05`.

**uom.csv** (optional): `item, uom, base_per_uom`, for example `DEMO-SKU-B,CS,12`. The base unit `EA` has factor 1.

PO number and item are trimmed and upper-cased. Lot is trimmed. Quantities are `decimal.Decimal`. Quantity in base units = `qty * base_per_uom`. A non-EA UoM without a factor row is never guessed: `MAT006` fires and the row is left out of the quantity rules.

## Rules

Tolerance: a difference `d = abs(a - b)` is within tolerance when `d <= tol-abs` or `d <= tol-pct * max(a, b)`. Both default to 0 (exact match). `tol-pct` is a fraction (0.02 = 2 percent).

| Rule | Severity | Fires when |
| --- | --- | --- |
| MAT001 | ERROR | `(po, item)` is shipped but not ordered, or the PO is not in `po.csv` |
| MAT002 | ERROR | `(po, item)` is received but not shipped on any 856 for that PO |
| MAT003 | ERROR | shipped, at least one 944 exists for the PO, but the item is not received |
| MAT004 | ERROR / WARN | ERROR: shipped > ordered beyond tolerance. WARN: shipped < ordered beyond tolerance and the PO due date is before today |
| MAT005 | ERROR | received differs from shipped beyond tolerance (`short` or `over`) |
| MAT006 | ERROR | unknown UoM factor for a non-EA row (PO, 856 or 944) |
| MAT007 | ERROR | a received lot is not on any 856 line for that `(po, item)` |
| MAT008 | ERROR | a shipped lot is not received, when the item is received |
| MAT009 | ERROR | lot quantity differs between 856 and 944 beyond tolerance, when the lot is in both |
| MAT010 | ERROR / INFO | an 856 PO has no 944. ERROR when `today > ship date + transit-days`, else INFO (in transit). Uses the latest ship date |
| MAT011 | ERROR | the same shipment id is in more than one 856, or the same receipt id in more than one 944 |
| MAT012 | ERROR | cumulative received > ordered beyond tolerance, even when it matches the 856 |
| MAT013 | WARN | a 944 PO number has no 856 at all |

Interpretation notes (the spec leaves these open):
- Rules that compare two quantities (`MAT004`, `MAT005`, `MAT009`, `MAT012`) run only when both sides exist for the key. A missing side is covered by `MAT001`, `MAT002` or `MAT003`.
- `MAT012` needs an ordered quantity. An item that is not on the PO is covered by `MAT001`.
- Lot rules `MAT007` to `MAT009` compare non-blank lots only. Blank-lot quantities count in the item totals.
- `MAT006` gives one finding per `(po, item)`. It lists each source and UoM. A key with an unknown-UoM row skips the quantity rules.
- `MAT011` gives one finding per repeated id. Both documents still count in the totals.
- The PO due date for an item is the earliest due date of its PO lines.

Findings sort by PO, item, lot, rule. `findings.csv` columns: `rule, severity, po, item, lot, ordered, shipped, received, message`. Quantities are in base units and blank when they do not apply.

## How it links the three documents

It links by PO number only. It builds three tables keyed by `(po, item)`: `ordered` (sum of PO lines), `shipped` (sum of every 856 `SN1` for that PO and item across all files) and `received` (sum of every 944 `W07`). Lot tables are keyed by `(po, item, lot)`. Two 856 files for one PO that sum to one 944 are clean.

## Relation to other projects

The 856 and 944 layouts are the same synthetic 4010-style layouts as `x12-edi-validator`. The report design (Decimal math, UoM factor file, `findings.csv`, `findings.json`, `report.md`, exit codes) follows `inventory-reconciler`. This tool has its own small X12 reader. It does not import or copy code from either project.

## Limits

- No price, cost, freight or invoice matching. No EDI acknowledgments. No currency handling.
- No fuzzy item matching. Items match by exact trimmed, upper-cased text.
- Only the layouts above. Other X12 versions and other segments are ignored.
- No envelope validation.
- Read-only. The tool writes only to the `--out` folder.

## Design notes

- Standard library only. `decimal.Decimal` for all quantities.
- `rules.py` has no file I/O. `x12.py` and `inputs.py` read files. `report.py` formats output.
- The sample data is fixed (no randomness). `planted.json` lists every planted defect, and a test checks that the demo finds exactly those.

All data in this repository is synthetic. Names, part numbers and PO numbers are fake.

## License

MIT. See [LICENSE](LICENSE).
