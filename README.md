# EnergyHourQC

**A read-only, reproducible pre-flight audit for annual hourly energy datasets.**

[中文说明](README.zh-CN.md) · [Data contract](docs/contract.md) · [Roadmap](docs/roadmap.md) · [Contributing](CONTRIBUTING.md)

## Motivation

Annual energy simulations often assume a complete hourly calendar. Row counts alone do not prove that a CSV contains every expected interval: a missing hour can be concealed by a duplicate. Time zones, daylight saving time, leap years, non-finite values and inconsistent unit conventions can silently invalidate energy-balance results. EnergyHourQC is a small, standalone quality gate that reports these issues before inputs enter a simulation. It does not clean, impute, resample or silently change data.

The tool is intended for researchers and engineers working with renewable generation, demand, storage and other hourly energy datasets. It complements tools such as pandas, PyPSA and PUDL rather than replacing their data processing or modeling workflows. No integration or endorsement by those projects is claimed.

## Install and try locally

Requires Python 3.10+ and IANA time-zone data (Python's `zoneinfo`; `tzdata` is installed automatically on Windows). The initial source package is not yet published to PyPI.

```sh
python -m pip install .
python examples/make_demo.py demo
energyhourqc demo/clean.csv --contract examples/contract.json --report demo/clean-report.json
energyhourqc demo/defective.csv --contract examples/contract.json --report demo/defective-report.json
```

The first command audits a generated, **synthetic** 2025 dataset and should return `PASS` (exit 0) with 8,760 hours. The second has exactly the same row count but a missing hour, duplicate hour and out-of-bounds value, and should return `FAIL` (exit 1). Reports are JSON, and existing output files are never overwritten.

Example report excerpt (clean synthetic case):

```json
{
  "status": "PASS",
  "expected_hours": 8760,
  "unique_on_grid_hours": 8760,
  "coverage_fraction": 1.0,
  "findings": {},
  "annual_energy_totals": {
    "wind_mw": {"value": 438000.0, "unit": "MWh"},
    "load_mw": {"value": 525600.0, "unit": "MWh"}
  }
}
```

## What v0.1.0 checks

| Check | Behavior |
|---|---|
| Calendar | Build a full expected hourly grid from local-year boundaries, in UTC; handle leap years and DST |
| Timestamp | Detect missing, duplicate, out-of-order, off-grid and outside-year intervals |
| DST | Reject ambiguous or nonexistent naive local timestamps; accept offset-aware timestamps |
| CSV schema | Validate required columns and malformed rows |
| Values | Detect missing, invalid, non-finite and explicitly out-of-bounds numbers |
| Provenance | SHA-256 fingerprints of raw CSV bytes and canonical JSON contract; source declaration |
| Totals | Sum interval energy or integrate declared hourly average power only if all checks pass |

### Python API

```python
from energyhourqc import audit_file, load_config
report = audit_file("demo/clean.csv", load_config("examples/contract.json"))
assert report["status"] == "PASS"
```

### Data contract

```json
{
  "year": 2025,
  "timezone": "Asia/Shanghai",
  "timestamp_column": "timestamp",
  "source": "Synthetic demonstration",
  "columns": {
    "wind_mw": {"unit": "MW", "min": 0, "max": 100},
    "load_mw": {"unit": "MW", "min": 0, "max": 100}
  }
}
```

Exit codes: `0` all checks passed; `1` audit findings; `2` invalid contract, unreadable/unparseable CSV or output error. The detailed report includes counts and at most ten examples per finding. Example line numbers refer to CSV reader physical lines.

## Scope and limitations

One CSV must represent one complete local calendar year on a regular one-hour UTC grid, with each timestamp representing the start of an interval. Input is UTF-8 CSV. Each numeric column must declare units; values must already be converted consistently. Explicit offsets are authoritative; naive timestamps must resolve uniquely in the declared IANA zone. In a zone whose offset changes by a non-hour increment, an hourly local-clock schedule may not match this UTC grid. Offset databases may change over time; record the environment/time-zone data version for reproducibility. Power totals assume each power value represents an average over the following hour, and energy totals assume interval energy, not cumulative meter readings. A PASS is not evidence of physical correctness, reliable measurements, or externally verified provenance. Range checks are user-specified, not universal physics constraints. The tool reads the entire input in memory and is aimed at annual hourly inputs, not large streaming data.

No field or report is uploaded by the tool. Reports include the contract, timestamps and source declaration: review them before public sharing. The source file is never changed. No proprietary datasets are included.

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

The GitHub Actions workflow runs the tests on Linux and Windows. The first public release and cross-platform CI have yet to be executed; see the release checklist. The project is proposed for active, community-oriented development; it does not claim existing deployments, third-party users, citations, or integrations.

## License

MIT. See [LICENSE](LICENSE).
