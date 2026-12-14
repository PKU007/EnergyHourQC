# Reproducible case study: EIA ERCOT 2024 hour-ending labels

## Question and evidence

The [EIA Hourly Electric Grid Monitor](https://www.eia.gov/electricity/gridmonitor/) documents hour-ending time labels. The user reported that for a 2024 ERCOT demand series, correct interval-start normalization gave a PASS over 8,784 hours. Treating hour endings as starts and selecting the year without shifting also gave a PASS but undercounted annual energy by 3,590 MWh. This figure has **not been independently reproduced** from a fixed workbook snapshot; the specific workbook, original hash, demand column, units and calendar timezone must be recorded before treating it as a benchmark. The public EIA dataset may receive revisions.

## Boundary identity

Let A and B be the UTC instants corresponding to January 1 of the selected local year and January 1 of the next local year. For hour-ending timestamps t and associated hourly energy e(t):

- Correct interval selection: A < t <= B; normalize t to t minus one hour.
- Misdeclared interval-start selection: A <= t < B; do not shift.
- If both grids are complete, the annual difference is e(B) - e(A).

For a mean-power column measured in MW, multiply each hourly value by one hour before interpreting it as MWh. A synthetic regression test with 100 MWh at A and 450 MWh at B verifies a 350 MWh difference. With the correct hour-ending declaration, a prematurely selected grid fails with an outside-year label and a missing final hour. However, when the data are falsely declared as interval starts, both complete grids may pass. A structural audit does not independently establish timestamp semantics.

## Reproduction

1. Obtain the ERCOT hourly demand data from EIA; keep the original file and record its download URL, retrieval date, and EIA metadata. Retain the boundary records at **both** A and B. Do not prefilter on displayed year or remove duplicated local DST labels.
2. Identify the actual UTC or offset-aware hour-ending timestamp field, demand field, units (hourly mean MW or hourly energy MWh), sheet/header row (if XLSX), and the statistical calendar timezone. Choose UTC input for a genuine UTC column; do not label local clock values UTC. The example below illustrates a Central-time calendar; use UTC if that is the stated study boundary. This choice can change the difference.
3. From a checkout of v0.2.0, install with `python -m pip install .`. For XLSX, additionally install `python -m pip install openpyxl`.
4. Substitute the actual file, field names and header row in the following command (the names are illustrative, not asserted EIA headers).

```sh
python examples/compare_hour_ending.py ERCOT.xlsx --sheet "YOUR_SHEET" --header-row 1 --timestamp-column "YOUR_UTC_HOUR_END_COLUMN" --demand-column "YOUR_DEMAND_COLUMN" --year 2024 --calendar-timezone America/Chicago --input-timezone UTC --unit MWh --out-dir ercot-2024-comparison
```

For CSV, omit --sheet. The script extracts two windows, sorts the extracted records by UTC (a documented transformation, not an audit of source row order), retains duplicates, writes both contracts and CSVs, and audits them. It does not download, fill gaps, change demand values or overwrite an existing output directory. Ambiguous naive timestamps fail closed; use a UTC or offset-aware field. A successful comparison writes both annual totals, boundary-hour energy values, their difference, reconciliation residual, source SHA-256 and extraction parameters in comparison.json. It exits 1 if either report fails or the boundary identity cannot be verified, 2 for input/processing errors.

## Report the result

Share the verified source identifier and SHA-256, retrieval date, chosen fields/units/calendar timezone, both reports and the comparison summary when permitted by the data terms. Do not publish a claimed measured result until the reproduction is complete. A PASS tests the declared contract, not the correctness of the EIA source data.
