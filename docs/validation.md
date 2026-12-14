# Initial validation record

Local validation of the 0.1.0 release candidate on Linux, Python 3.13.5:

- Built the Python wheel locally, installed the resulting wheel in a separate virtual environment and ran the CLI.
- All 19 standard-library unit tests passed, including on the installed wheel.
- Clean synthetic case: PASS, 8760 rows, 8760 unique expected hours, wind 438000 MWh, load 525600 MWh.
- Defective synthetic case: FAIL, 8760 rows, 8759 unique expected hours, one duplicated timestamp, one missing timestamp and one out-of-bounds value; annual totals suppressed.

Reproduce the tests and examples using the README instructions. Example reports are checked in for illustration. Different platform line endings or timezone database versions can change file hashes or historical timezone interpretation. Windows and Python 3.10 CI are configured but not yet run. No external adoption, empirical validation of real energy data, or production performance is claimed.
