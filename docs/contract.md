# Data contract v1

The contract is a JSON object. Unknown or duplicate JSON keys are rejected.

| Field | Meaning |
|---|---|
| `year` | Integer local calendar year, 1900–2099 |
| `timezone` | IANA zone, such as `UTC`, `Asia/Shanghai`, or `America/New_York` |
| `timestamp_column` | CSV header containing interval-start timestamps; default `timestamp` |
| `source` | Optional textual provenance declaration; not independently verified |
| `columns` | Nonempty object mapping required numeric column names to specs with `unit` (nonempty text), optional finite `min` and `max` (inclusive) |

CSV must have a unique header and equal-width rows. Extra unlisted columns are ignored. Timestamp strings must contain a full ISO date and time with minutes, optionally seconds and an offset. `Z` is UTC. Naive strings are interpreted in the contract zone. The UTC grid begins at local January 1 00:00 inclusive and stops at the following local January 1 00:00 exclusive. Unresolvable year boundaries or non-integer-hour year lengths are rejected. A nominal year normally contains 8760 or 8784 intervals; historical timezone changes can alter the count. DST overlaps require explicit offsets; nonexistent naive times are rejected. No timezone is inferred from values.

`coverage_fraction` is unique on-grid timestamps divided by expected grid size, **not** numerical completeness. `findings` may include multiple codes for the same row. An empty finding set is required for a PASS. All aggregates are suppressed on FAIL. Recognized power units are W, kW, MW, GW (hourly mean power); recognized interval energy units are Wh, kWh, MWh, GWh. Other declared units are validated but not aggregated. The tool performs no unit conversion, physical modeling or imputation.

The report fingerprints exact CSV bytes and a sorted, compact UTF-8 serialization of the parsed contract; different raw JSON formatting may produce the same contract hash. Report output is deterministic for identical inputs under the same software/timezone environment. The report includes the declared source, contract and selected timestamps; do not publish sensitive metadata. Use private test fixtures for confidential datasets.
