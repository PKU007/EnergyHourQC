"""CLI: 0 PASS, 1 failed checks, 2 input or output error."""
import argparse
import json
import sys
from pathlib import Path
from . import audit_file, load_config, InputError, __version__


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("csv", help="UTF-8 CSV with declared hourly interval starts or ends")
    parser.add_argument("--contract", required=True, help="JSON data contract")
    parser.add_argument("--report", help="new JSON output file (existing files never overwritten)")
    args = parser.parse_args(argv)
    try:
        report = audit_file(args.csv, load_config(args.contract))
        body = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if args.report:
            with Path(args.report).open("x", encoding="utf-8") as out:
                out.write(body)
        else:
            print(body, end="")
        return 0 if report["status"] == "PASS" else 1
    except (InputError, OSError, UnicodeError) as exc:
        print(f"energyhourqc: {exc}", file=sys.stderr)
        return 2
