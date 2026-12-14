# Changelog

## 0.2.0 — timestamp semantics and year boundaries

- Backward-compatible contract extension: explicit interval starts/ends, independent input and calendar timezones, and integer 60-minute interval validation.
- UTC normalization before calendar checks; report schema 1.1 records assumptions and conversion provenance.
- Seven additional semantic regression tests, including leap-year boundary energy bias, premature year selection and DST.
- CSV/XLSX hour-ending comparison example with source fingerprints, two contracts/reports and boundary reconciliation.
- English and Chinese documentation and an EIA/ERCOT case-study reproduction procedure. The reported 3,590 MWh result remains unverified independently; synthetic fixtures use a distinct known 350 MWh difference.

## 0.1.0 — initial release

- Hourly CSV contract validation, annual UTC grid, time zone and DST checks.
- Numeric completeness and range checks, deterministic JSON findings, input fingerprints and conditional energy aggregation.
- Synthetic demo, regression tests, CLI and Python API, documentation and CI configuration.
