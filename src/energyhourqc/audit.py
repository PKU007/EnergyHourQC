"""Deterministic, read-only audit of a local-year hourly CSV."""
import csv
import hashlib
import io
import json
import math
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

UTC = timezone.utc
HOUR = timedelta(hours=1)
# Interval starts, full dates and explicit minutes; optional seconds and offset.
STAMP = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})?\Z")

class InputError(ValueError):
    """Invalid contract or unreadable input."""


def _finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _validate(cfg):
    if not isinstance(cfg, dict):
        raise InputError("contract must be a JSON object")
    if set(cfg) - {"year", "timezone", "timestamp_column", "columns", "source", "timestamp_semantics", "input_timezone", "interval_minutes"}:
        raise InputError("unknown contract keys")
    year = cfg.get("year")
    if type(year) is not int or not 1900 <= year <= 2099:
        raise InputError("year must be an integer from 1900 through 2099")
    try:
        zone = ZoneInfo(cfg["timezone"])
    except (KeyError, TypeError, ValueError, ZoneInfoNotFoundError) as exc:
        raise InputError("valid IANA timezone required; install tzdata if needed") from exc
    semantics = cfg.get("timestamp_semantics", "interval_start")
    if semantics not in ("interval_start", "interval_end"):
        raise InputError("timestamp_semantics must be interval_start or interval_end")
    minutes = cfg.get("interval_minutes", 60)
    if type(minutes) is not int or minutes != 60:
        raise InputError("only 60-minute intervals are supported")
    try:
        input_zone = ZoneInfo(cfg.get("input_timezone", cfg["timezone"]))
    except (TypeError, ValueError, ZoneInfoNotFoundError) as exc:
        raise InputError("valid IANA input_timezone required") from exc
    stamp = cfg.get("timestamp_column", "timestamp")
    if not isinstance(stamp, str) or not stamp:
        raise InputError("timestamp_column must be nonempty text")
    columns = cfg.get("columns")
    if not isinstance(columns, dict) or not columns or stamp in columns:
        raise InputError("columns must be a nonempty mapping excluding timestamp_column")
    for name, spec in columns.items():
        if not isinstance(name, str) or not name or not isinstance(spec, dict):
            raise InputError("invalid column specification")
        if set(spec) - {"unit", "min", "max"}:
            raise InputError(f"unknown specification keys for {name}")
        if not isinstance(spec.get("unit"), str) or not spec["unit"].strip():
            raise InputError(f"explicit unit required for {name}")
        for bound in ("min", "max"):
            if bound in spec and not _finite(spec[bound]):
                raise InputError(f"{name}.{bound} must be finite")
        if spec.get("min", -math.inf) > spec.get("max", math.inf):
            raise InputError(f"reversed bounds for {name}")
    if "source" in cfg and not isinstance(cfg["source"], str):
        raise InputError("source must be text")
    return year, zone, input_zone, stamp, columns, semantics


def load_config(path):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise InputError(f"duplicate JSON key: {k}")
            result[k] = v
        return result
    try:
        cfg = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)
    except (OSError, UnicodeError, ValueError) as exc:
        raise InputError(f"cannot read contract: {exc}") from exc
    _validate(cfg)
    return cfg


def _local_candidates(naive, zone):
    candidates = set()
    for fold in (0, 1):
        utc = naive.replace(tzinfo=zone, fold=fold).astimezone(UTC)
        if utc.astimezone(zone).replace(tzinfo=None) == naive:
            candidates.add(utc)
    return candidates


def _parse(raw, zone):
    raw = raw.strip()
    if not STAMP.fullmatch(raw):
        return None, "invalid_timestamp"
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            return dt.astimezone(UTC), None
        choices = _local_candidates(dt, zone)
        if len(choices) != 1:
            return None, "ambiguous_local_time" if choices else "nonexistent_local_time"
        return next(iter(choices)), None
    except (ValueError, OverflowError):
        return None, "invalid_timestamp"


def _normalize(raw, input_zone, semantics):
    dt, err = _parse(raw, input_zone)
    if err is None and semantics == "interval_end":
        try:
            dt -= HOUR
        except OverflowError:
            return None, "invalid_timestamp"
    return dt, err


def _expected(year, zone):
    bounds = [_local_candidates(datetime(y, 1, 1), zone) for y in (year, year + 1)]
    if any(len(b) != 1 for b in bounds):
        raise InputError("local year boundaries are not unambiguous")
    start, end = [next(iter(b)) for b in bounds]
    n = (end - start) / HOUR
    if n != int(n) or n <= 0:
        raise InputError("local year does not span an integer number of hours")
    return [start + i * HOUR for i in range(int(n))], start, end


def _iso(dt):
    return dt.isoformat().replace("+00:00", "Z")


def audit_file(path, config):
    """Audit CSV against the contract; reports contain UTC timestamps, not row values.

    Explicit offsets are authoritative; naive timestamps use input_timezone
    (default timezone). Declared interval ends are shifted in UTC before auditing.
    No input is modified and no missing values are filled.
    """
    year, zone, input_zone, stamp, columns, semantics = _validate(config)
    expected, start, end = _expected(year, zone)
    target = set(expected)
    try:
        payload = Path(path).read_bytes()
        source = io.StringIO(payload.decode("utf-8-sig"), newline="")
    except (OSError, UnicodeError) as exc:
        raise InputError(f"cannot read UTF-8 CSV: {exc}") from exc
    counts = Counter()
    examples = {}
    seen = Counter()
    on_grid = set()
    values = {col: [] for col in columns}
    row_count = 0
    last = None

    def add(code, detail=None):
        counts[code] += 1
        if detail is not None and len(examples.setdefault(code, [])) < 10:
            examples[code].append(detail)

    try:
        reader = csv.reader(source, strict=True)
        header = next(reader, None)
        if not header or len(set(header)) != len(header):
            raise InputError("missing or duplicate CSV headers")
        required = [stamp, *columns]
        if any(c not in header for c in required):
            raise InputError("missing required CSV columns: " + ", ".join(c for c in required if c not in header))
        ix = {name: header.index(name) for name in required}
        for row in reader:
            row_count += 1
            line = reader.line_num
            if len(row) != len(header):
                add("malformed_row", {"line": line})
                continue
            dt, err = _normalize(row[ix[stamp]], input_zone, semantics)
            if err:
                add(err, {"line": line})
            else:
                seen[dt] += 1
                if seen[dt] > 1:
                    add("duplicate_timestamp", {"line": line, "utc": _iso(dt)})
                if last is not None and dt < last:
                    add("out_of_order", {"line": line})
                last = dt
                if dt < start or dt >= end:
                    add("outside_year", {"line": line, "utc": _iso(dt)})
                elif dt not in target:
                    add("off_grid_timestamp", {"line": line, "utc": _iso(dt)})
                else:
                    on_grid.add(dt)
            for name, spec in columns.items():
                raw = row[ix[name]].strip()
                detail = {"line": line, "column": name}
                if not raw:
                    add("missing_value", detail)
                    continue
                try:
                    val = float(raw)
                except ValueError:
                    add("invalid_number", detail)
                    continue
                if not math.isfinite(val):
                    add("nonfinite_number", detail)
                    continue
                if not spec.get("min", -math.inf) <= val <= spec.get("max", math.inf):
                    add("out_of_bounds", detail)
                values[name].append(val)
    except csv.Error as exc:
        raise InputError(f"CSV parsing error near line {reader.line_num}: {exc}") from exc
    missing = sorted(target - on_grid)
    if missing:
        counts["missing_timestamp"] = len(missing)
        examples["missing_timestamp"] = [{"utc": _iso(t)} for t in missing[:10]]
    totals = {}
    # For power columns, values must represent average power over one hour.
    # Do not report misleading annual totals if any check fails.
    if not counts:
        for name, spec in columns.items():
            unit = spec["unit"]
            if unit in {"W", "kW", "MW", "GW", "Wh", "kWh", "MWh", "GWh"}:
                try:
                    total = math.fsum(values[name])
                    if not math.isfinite(total):
                        raise OverflowError
                except OverflowError:
                    add("aggregate_overflow", {"column": name})
                    break
                totals[name] = {"value": total, "unit": unit + "h" if unit.endswith("W") else unit}
    passed = not counts
    return {
        "report_version": "1.1", "tool_version": "0.2.0",
        "timestamp_normalization": {
            "input_semantics": semantics,
            "semantics_explicit": "timestamp_semantics" in config,
            "input_timezone": input_zone.key,
            "calendar_timezone": zone.key,
            "interval_minutes": 60,
            "utc_shift_minutes": -60 if semantics == "interval_end" else 0,
            "output_semantics": "interval_start",
            "independently_verified": False,
        },
        "status": "PASS" if passed else "FAIL",
        "input_sha256": hashlib.sha256(payload).hexdigest(),
        "contract_sha256": hashlib.sha256(json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest(),
        "contract": config, "rows": row_count,
        "expected_hours": len(expected), "unique_on_grid_hours": len(on_grid),
        "coverage_fraction": len(on_grid) / len(expected),
        "start_utc": _iso(start), "end_exclusive_utc": _iso(end),
        "findings": {code: {"count": n, "examples": examples.get(code, [])} for code, n in sorted(counts.items())},
        "annual_energy_totals": totals if passed else None,
        "notes": ["Timestamp coverage is not numeric-data completeness.", "Units and source claims are declared, not independently verified.", "Timestamp semantics are declared, not inferred or independently verified.", "No imputation or source modification."]
    }
