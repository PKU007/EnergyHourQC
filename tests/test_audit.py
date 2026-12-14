import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from energyhourqc import audit_file, load_config, InputError

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'input.csv'
        self.contract = Path(self.tmp.name) / 'contract.json'
        self.cfg = {'year': 2025, 'timezone': 'UTC', 'columns': {'power': {'unit': 'MW', 'min': 0, 'max': 100}, 'temp': {'unit': 'degC', 'min': -100, 'max': 100}}}

    def rows(self, year=2025, zone='UTC', aware=True):
        z = ZoneInfo(zone)
        start = datetime(year, 1, 1, tzinfo=z).astimezone(timezone.utc)
        end = datetime(year + 1, 1, 1, tzinfo=z).astimezone(timezone.utc)
        return [[(start + timedelta(hours=i)).astimezone(z).replace(tzinfo=None if not aware else z).isoformat(), '2', '25'] for i in range(int((end-start).total_seconds()/3600))]

    def write(self, rows, header=('timestamp','power','temp')):
        with self.path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f); writer.writerow(header); writer.writerows(rows)

    def report(self, rows):
        self.write(rows)
        return audit_file(self.path, self.cfg)

    def test_full_year(self):
        r = self.report(self.rows())
        self.assertEqual(r['status'], 'PASS')
        self.assertEqual(r['expected_hours'], 8760)
        self.assertEqual(r['annual_energy_totals'], {'power': {'value': 17520.0, 'unit': 'MWh'}})
        self.assertEqual(r['coverage_fraction'], 1)

    def test_leap_year(self):
        self.cfg['year'] = 2024
        r = self.report(self.rows(2024))
        self.assertEqual((r['status'], r['expected_hours']), ('PASS', 8784))

    def test_local_year_shanghai(self):
        self.cfg['timezone'] = 'Asia/Shanghai'
        r = self.report(self.rows(zone='Asia/Shanghai', aware=False))
        self.assertEqual(r['status'], 'PASS')
        self.assertEqual(r['start_utc'], '2024-12-31T16:00:00Z')

    def test_dst_offset_aware(self):
        self.cfg['timezone'] = 'America/New_York'
        self.assertEqual(self.report(self.rows(zone='America/New_York'))['status'], 'PASS')

    def test_dst_naive_ambiguous_nonexistent(self):
        self.cfg['timezone'] = 'America/New_York'
        r = self.report([['2025-11-02T01:00', '1', '25'], ['2025-03-09T02:00', '1', '25']])
        self.assertEqual(r['findings']['ambiguous_local_time']['count'], 1)
        self.assertEqual(r['findings']['nonexistent_local_time']['count'], 1)

    def test_equal_row_count_can_hide_defects(self):
        rows = self.rows(); rows.pop(10); rows.insert(20, rows[19].copy())
        r = self.report(rows)
        self.assertEqual(r['rows'], 8760)
        self.assertEqual(r['status'], 'FAIL')
        self.assertEqual(r['findings']['missing_timestamp']['count'], 1)
        self.assertEqual(r['findings']['duplicate_timestamp']['count'], 1)
        self.assertIsNone(r['annual_energy_totals'])

    def test_missing_year_edges(self):
        r = self.report(self.rows()[1:-1])
        self.assertEqual(r['findings']['missing_timestamp']['count'], 2)

    def test_duplicate_same_instant_different_offset(self):
        r = self.report([['2025-01-01T00:00Z','1','25'], ['2025-01-01T08:00+08:00','1','25']])
        self.assertEqual(r['findings']['duplicate_timestamp']['count'], 1)

    def test_off_grid_invalid_outside(self):
        r = self.report([['2025-01-01T00:30Z','1','25'], ['2024-12-31T23:00Z','1','25'], ['2025-01-01','1','25']])
        for key in ['off_grid_timestamp','outside_year','invalid_timestamp','out_of_order']:
            self.assertEqual(r['findings'][key]['count'], 1)

    def test_invalid_numbers(self):
        rows = self.rows()[:5]
        for row, value in zip(rows, ['', 'abc', 'NaN', 'Infinity', '-1']): row[1] = value
        r = self.report(rows)
        self.assertEqual(r['findings']['missing_value']['count'], 1)
        self.assertEqual(r['findings']['invalid_number']['count'], 1)
        self.assertEqual(r['findings']['nonfinite_number']['count'], 2)
        self.assertEqual(r['findings']['out_of_bounds']['count'], 1)

    def test_malformed_row(self):
        self.assertEqual(self.report([['2025-01-01T00:00Z','1']])['findings']['malformed_row']['count'], 1)

    def test_csv_header_validation(self):
        for header in [('timestamp','temp'), ('timestamp','power','power','temp')]:
            self.write([], header)
            with self.assertRaises(InputError): audit_file(self.path, self.cfg)

    def test_contract_validation(self):
        for invalid in [dict(self.cfg, year=True), dict(self.cfg, timezone='Mars/Olympus'), dict(self.cfg, columns={'power': {'unit': 'MW','min': 3,'max': 2}}), dict(self.cfg, columns={'power': {'unit':'MW','min':10**400}})]:
            with self.assertRaises(InputError): audit_file(self.path, invalid)

    def test_duplicate_json_key(self):
        self.contract.write_text('{"year": 2025, "year": 2024}', encoding='utf-8')
        with self.assertRaises(InputError): load_config(self.contract)

    def test_deterministic_read_only(self):
        self.write(self.rows()); before = self.path.read_bytes()
        a = audit_file(self.path, self.cfg); b = audit_file(self.path, self.cfg)
        self.assertEqual(a, b)
        self.assertEqual(a['input_sha256'], hashlib.sha256(before).hexdigest())
        self.assertEqual(before, self.path.read_bytes())

    def test_report_caps_examples(self):
        r = self.report([])
        self.assertEqual(r['findings']['missing_timestamp']['count'], 8760)
        self.assertEqual(len(r['findings']['missing_timestamp']['examples']), 10)

    def test_energy_columns_not_integrated_twice(self):
        self.cfg['columns']['power']['unit'] = 'kWh'
        r = self.report(self.rows())
        self.assertEqual(r['annual_energy_totals']['power'], {'value': 17520, 'unit': 'kWh'})

    def test_aggregate_overflow(self):
        self.cfg['columns']['power'].pop('max')
        rows = self.rows()
        for row in rows: row[1] = '1e308'
        r = self.report(rows)
        self.assertEqual(r['status'], 'FAIL')
        self.assertEqual(r['findings']['aggregate_overflow']['count'], 1)
        self.assertIsNone(r['annual_energy_totals'])

    def test_cli_status_and_no_overwrite(self):
        self.contract.write_text(json.dumps(self.cfg), encoding='utf-8')
        self.write(self.rows())
        cmd = [sys.executable, '-m','energyhourqc', str(self.path), '--contract', str(self.contract)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)['status'], 'PASS')
        out = Path(self.tmp.name) / 'report.json'
        self.assertEqual(subprocess.run(cmd + ['--report', str(out)], capture_output=True).returncode, 0)
        before = out.read_bytes()
        self.assertEqual(subprocess.run(cmd + ['--report', str(out)], capture_output=True).returncode, 2)
        self.assertEqual(out.read_bytes(), before)
        self.write([])
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
        self.path.unlink()
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)

if __name__ == '__main__': unittest.main()
