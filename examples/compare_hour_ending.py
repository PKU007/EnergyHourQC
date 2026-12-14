"""Reproduce hour-ending boundary bias from a local CSV/XLSX (no downloads)."""
import argparse
import csv
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from energyhourqc import audit_file, InputError
from energyhourqc.audit import _expected, _parse, _iso, HOUR


def input_rows(path, sheet, header_row, timestamp, demand):
    def select(rows):
        rows = iter(rows)
        for _ in range(header_row - 1):
            next(rows, None)
        header = next(rows, None)
        if not header or header.count(timestamp) != 1 or header.count(demand) != 1 or timestamp == demand:
            raise InputError("choose unique, distinct timestamp and demand column names")
        a, b = header.index(timestamp), header.index(demand)
        for line, row in enumerate(rows, header_row + 1):
            if len(row) <= max(a, b):
                if not row:
                    continue
                raise InputError(f"short row {line}")
            t, v = row[a], row[b]
            if t in (None, "") and v in (None, ""):
                continue
            yield line, t, v
    if path.suffix.lower() == ".xlsx":
        from openpyxl import load_workbook
        with path.open("rb") as f:
            wb = load_workbook(f, read_only=True, data_only=True)
            try:
                if not sheet or sheet not in wb.sheetnames:
                    raise InputError(f"select --sheet from {wb.sheetnames}")
                yield from select(wb[sheet].iter_rows(values_only=True))
            finally:
                wb.close()
    else:
        with path.open(encoding="utf-8-sig", newline="") as f:
            yield from select(csv.reader(f, strict=True))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--sheet", help="exact XLSX worksheet name")
    p.add_argument("--header-row", type=int, default=1)
    p.add_argument("--timestamp-column", required=True)
    p.add_argument("--demand-column", required=True)
    p.add_argument("--year", type=int, default=2024)
    p.add_argument("--calendar-timezone", required=True)
    p.add_argument("--input-timezone", required=True, help="zone for naive timestamps; use a UTC column when available")
    p.add_argument("--unit", required=True, choices=["MW", "MWh"])
    p.add_argument("--out-dir", type=Path, required=True)
    a = p.parse_args()
    if not 1900 <= a.year <= 2099 or a.header_row < 1:
        p.error("invalid year or header row")
    try:
        start_zone, input_zone = ZoneInfo(a.calendar_timezone), ZoneInfo(a.input_timezone)
        _, start, end = _expected(a.year, start_zone)
        raw_hash = hashlib.sha256(a.input.read_bytes()).hexdigest()
        rows = []
        for line, raw, value in input_rows(a.input, a.sheet, a.header_row, a.timestamp_column, a.demand_column):
            label = raw.isoformat() if isinstance(raw, datetime) else str(raw)
            dt, err = _parse(label, input_zone)
            if err:
                raise InputError(f"source row {line}: {err}; choose a UTC/offset-aware timestamp column")
            if start <= dt <= end:
                rows.append((dt, value))
        if raw_hash != hashlib.sha256(a.input.read_bytes()).hexdigest():
            raise InputError("source changed during extraction")
        rows.sort(key=lambda row: row[0])
        a.out_dir.mkdir(parents=True, exist_ok=False)
        cfg = {"year": a.year, "timezone": a.calendar_timezone, "input_timezone": "UTC",
               "timestamp_column": "timestamp", "interval_minutes": 60,
               "source": "Hour-ending comparison from local input; see comparison.json for source hash",
               "columns": {"demand": {"unit": a.unit, "min": 0}}}
        reports = {}
        for name, semantics, selected in [
            ("correct", "interval_end", [(t, v) for t, v in rows if start < t <= end]),
            ("misdeclared", "interval_start", [(t, v) for t, v in rows if start <= t < end]),
        ]:
            contract = dict(cfg, timestamp_semantics=semantics)
            csv_path = a.out_dir / (name + ".csv")
            with csv_path.open("x", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["timestamp", "demand"])
                w.writerows((_iso(t), v) for t, v in selected)
            reports[name] = audit_file(csv_path, contract)
            (a.out_dir / (name + "-contract.json")).write_text(json.dumps(contract, indent=2), encoding="utf-8")
            (a.out_dir / (name + "-report.json")).write_text(json.dumps(reports[name], indent=2, allow_nan=False), encoding="utf-8")
        summary = {"source_file": a.input.name, "source_sha256": raw_hash, "sheet": a.sheet,
                   "header_row": a.header_row, "source_timestamp_column": a.timestamp_column,
                   "source_demand_column": a.demand_column, "source_input_timezone": a.input_timezone,
                   "calendar_timezone": a.calendar_timezone, "year": a.year, "declared_source_semantics": "interval_end",
                   "declared_unit": a.unit, "boundary_start_utc": _iso(start), "boundary_end_utc": _iso(end),
                   "status": {k: v["status"] for k, v in reports.items()}, "correct_minus_misdeclared_mwh": None}
        if all(r["status"] == "PASS" for r in reports.values()):
            previous = float(next(v for t, v in rows if t == start))
            last = float(next(v for t, v in rows if t == end))
            correct = reports["correct"]["annual_energy_totals"]["demand"]["value"]
            wrong = reports["misdeclared"]["annual_energy_totals"]["demand"]["value"]
            difference = correct - wrong
            residual = difference - (last - previous)
            summary.update(previous_year_last_hour_mwh=previous, current_year_last_hour_mwh=last,
                           correct_mwh=correct, misdeclared_mwh=wrong, correct_minus_misdeclared_mwh=difference,
                           boundary_identity_residual_mwh=residual,
                           boundary_identity_verified=math.isclose(difference, last - previous, rel_tol=1e-9, abs_tol=1e-5))
        (a.out_dir / "comparison.json").write_text(json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8")
        print(json.dumps(summary, indent=2, allow_nan=False))
        return 0 if summary.get("boundary_identity_verified") else 1
    except (InputError, ValueError, OSError, KeyError, ImportError, csv.Error) as exc:
        p.exit(2, f"comparison failed: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
