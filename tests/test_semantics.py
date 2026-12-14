"""Regression tests for declared semantics; all fixtures are synthetic."""
import csv
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from energyhourqc import audit_file, InputError

HOUR = timedelta(hours=1)
UTC = timezone.utc


class SemanticsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "input.csv"
        self.cfg = {"year": 2024, "timezone": "America/Chicago", "input_timezone": "UTC",
                    "timestamp_semantics": "interval_end", "interval_minutes": 60,
                    "columns": {"load": {"unit": "MWh", "min": 0}}}
        z = ZoneInfo(self.cfg["timezone"])
        self.start = datetime(2024, 1, 1, tzinfo=z).astimezone(UTC)
        self.end = datetime(2025, 1, 1, tzinfo=z).astimezone(UTC)
        self.ends = [self.start + i * HOUR for i in range(8785)]
        self.values = [100] + [200] * 8783 + [450]

    def audit(self, times, values, config=None):
        with self.path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["timestamp", "load"])
            w.writerows(zip(times, values))
        return audit_file(self.path, self.cfg if config is None else config)

    def test_end_semantics_and_boundary_bias(self):
        good = self.audit([t.isoformat() for t in self.ends[1:]], self.values[1:])
        wrong = self.audit([t.isoformat() for t in self.ends[:-1]], self.values[:-1],
                           dict(self.cfg, timestamp_semantics="interval_start"))
        self.assertEqual((good["status"], wrong["status"]), ("PASS", "PASS"))
        self.assertEqual(good["expected_hours"], 8784)
        self.assertEqual(wrong["expected_hours"], 8784)
        self.assertEqual(good["annual_energy_totals"]["load"]["value"] - wrong["annual_energy_totals"]["load"]["value"], 350)
        self.assertEqual(good["timestamp_normalization"]["utc_shift_minutes"], -60)
        self.assertFalse(good["timestamp_normalization"]["independently_verified"])

    def test_premature_year_cut_is_detected_with_end_semantics(self):
        r = self.audit([t.isoformat() for t in self.ends[:-1]], self.values[:-1])
        self.assertEqual(r["status"], "FAIL")
        self.assertEqual(r["findings"]["outside_year"]["count"], 1)
        self.assertEqual(r["findings"]["missing_timestamp"]["count"], 1)
        self.assertIsNone(r["annual_energy_totals"])

    def test_naive_utc_input_separate_from_calendar(self):
        r = self.audit([t.replace(tzinfo=None).isoformat() for t in self.ends[1:]], self.values[1:])
        self.assertEqual(r["status"], "PASS")
        self.assertEqual(r["start_utc"], "2024-01-01T06:00:00Z")

    def test_offset_aware_local_end_across_dst(self):
        z = ZoneInfo("America/Chicago")
        r = self.audit([t.astimezone(z).isoformat() for t in self.ends[1:]], self.values[1:], dict(self.cfg, input_timezone=z.key))
        self.assertEqual(r["status"], "PASS")

    def test_ambiguous_naive_end_rejected(self):
        r = self.audit(["2024-11-03T01:00"], [100], dict(self.cfg, input_timezone="America/Chicago"))
        self.assertEqual(r["findings"]["ambiguous_local_time"]["count"], 1)

    def test_legacy_contract_assumption_is_visible(self):
        cfg = dict(self.cfg)
        del cfg["timestamp_semantics"]
        r = self.audit([t.isoformat() for t in self.ends[:-1]], self.values[:-1], cfg)
        self.assertEqual(r["status"], "PASS")
        self.assertFalse(r["timestamp_normalization"]["semantics_explicit"])
        self.assertEqual(r["timestamp_normalization"]["input_semantics"], "interval_start")

    def test_invalid_semantic_contracts(self):
        for patch in ({"timestamp_semantics": "guess"}, {"interval_minutes": 30},
                      {"interval_minutes": 60.0}, {"input_timezone": "Invalid/Zone"}):
            with self.subTest(patch=patch), self.assertRaises(InputError):
                self.audit([], [], dict(self.cfg, **patch))
