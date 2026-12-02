import csv
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from benchmarks.run_benchmark import FIXTURE, evaluate, load_fixture, svg_chart, write_outputs


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = load_fixture(FIXTURE)

    def test_ground_truth_exists(self):
        self.assertEqual(len(self.fixture["cases"]), 12)

    def test_duplicate_cases_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = deepcopy(self.fixture)
            data["cases"].append(data["cases"][0])
            p = Path(tmp) / "data.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_fixture(p)

    def test_invalid_ground_truth_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = deepcopy(self.fixture)
            data["cases"][0]["expected_symbol"] = "DoesNotExist"
            p = Path(tmp) / "data.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_fixture(p)

    def test_mrr_and_hits(self):
        records, summary = evaluate(self.fixture)
        self.assertEqual(summary["case_count"], 12)
        self.assertEqual(sum(r["hit_at_1"] for r in records), 9)
        self.assertEqual(sum(r["hit_at_3"] for r in records), 9)
        self.assertEqual(summary["mrr"], 0.75)

    def test_repeats_do_not_change_ranks(self):
        a, _ = evaluate(self.fixture, repetitions=1)
        b, _ = evaluate(self.fixture, repetitions=3)
        self.assertEqual([r["rank"] for r in a], [r["rank"] for r in b])

    def test_bad_repetitions(self):
        for n in (0, 101, -5):
            with self.assertRaises(ValueError):
                evaluate(self.fixture, repetitions=n)

    def test_reports_roundtrip(self):
        rows, metrics = evaluate(self.fixture)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            write_outputs(rows, metrics, path, "abc")
            with (path / "raw_results.csv").open(newline="", encoding="utf-8") as file:
                self.assertEqual(len(list(csv.DictReader(file))), 12)
            self.assertEqual(json.loads((path / "summary.json").read_text())["fixture_sha256"], "abc")
            self.assertIn("Synthetic", (path / "chart.svg").read_text())

    def test_svg_has_no_script(self):
        _, metrics = evaluate(self.fixture)
        self.assertNotIn("<script", svg_chart(metrics))


if __name__ == "__main__":
    unittest.main()
