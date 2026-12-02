import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.phase5_zod_cases import CASES, FIX, prepare
from benchmarks.real_repo_benchmark import DatasetError

class ZodPhase5Tests(unittest.TestCase):
    def test_manifest_has_two_distinct_real_ts_cases(self):
        self.assertEqual(len(CASES), 2)
        self.assertEqual(len({x[0] for x in CASES}), 2)
        self.assertTrue(all(x[2].endswith('.ts') for x in CASES))
        self.assertEqual(len(FIX), 40)

    def test_drafts_pending_and_written(self):
        with tempfile.TemporaryDirectory() as td:
            with patch('benchmarks.phase5_zod_cases.inspect_case', side_effect=lambda *a: {'review_status':'pending','review_note':'','fix_commit':a[5]} ) as probe:
                out = prepare(Path(td), 'zod', 'index.json', Path('reviews'))
            self.assertEqual(probe.call_count, 2)
            self.assertEqual(len(out), 2)
            self.assertTrue(all(json.loads(p.read_text())['review_status'] == 'pending' for p in out))
            self.assertTrue(all(json.loads(p.read_text())['review_note'] == '' for p in out))

    def test_existing_output_not_overwritten(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)/'reviews';out.mkdir();(out/'keep.txt').write_text('safe')
            with self.assertRaises(DatasetError): prepare(Path(td), 'zod', 'index.json', Path('reviews'))
            self.assertEqual((out/'keep.txt').read_text(), 'safe')

    def test_rejects_parent_traversal(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(DatasetError): prepare(Path(td), 'zod', 'index.json', Path('../elsewhere'))

    def test_failure_has_no_partial_drafts(self):
        with tempfile.TemporaryDirectory() as td:
            with patch('benchmarks.phase5_zod_cases.inspect_case', side_effect=[{'review_status':'pending'}, DatasetError('bad case')]):
                with self.assertRaises(DatasetError): prepare(Path(td), 'zod','index.json',Path('reviews'))
            self.assertFalse((Path(td)/'reviews').exists())

    def test_no_automatic_curator_approval(self):
        with tempfile.TemporaryDirectory() as td:
            with patch('benchmarks.phase5_zod_cases.inspect_case', return_value={'review_status':'pending','review_note':''}):
                paths=prepare(Path(td),'zod','index.json',Path('reviews'))
            for p in paths:
                self.assertNotEqual(json.loads(p.read_text())['review_status'], 'approved')

if __name__ == '__main__': unittest.main()
