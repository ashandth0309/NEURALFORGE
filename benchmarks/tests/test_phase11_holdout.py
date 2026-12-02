import tempfile
import unittest
from pathlib import Path
from benchmarks.phase11_holdout import CASES, DatasetError, prepare, score, inside

class Phase11Tests(unittest.TestCase):
    def test_two_distinct_external_repositories(self):
        self.assertEqual({c['repo'] for c in CASES},{'zustand','jotai'})
    def test_two_distinct_pinned_fixes(self):
        self.assertEqual(len({c['fix'] for c in CASES}),2)
        self.assertTrue(all(len(c['fix'])==40 for c in CASES))
    def test_query_does_not_reveal_symbol_name(self):
        self.assertTrue(all(c['expected_symbol'].lower() not in c['query'].lower() for c in CASES))
    def test_queries_fit_runner(self):
        self.assertTrue(all(0<len(c['query'])<=100 for c in CASES))
    def test_evidence_links(self):
        self.assertTrue(all(c['evidence_url'].startswith('https://github.com/') for c in CASES))
    def test_root_escape_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(DatasetError):inside(Path(t).parent/'outside',Path(t))
    def test_existing_dataset_preserved(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'cases.json';p.write_text('existing')
            with self.assertRaises(DatasetError):prepare(Path(t),p)
            self.assertEqual(p.read_text(),'existing')
    def test_existing_results_preserved(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);(r/'input.json').write_text('{}');(r/'results').mkdir()
            with self.assertRaises(DatasetError):score(r,r/'input.json',r/'results')

if __name__=='__main__':unittest.main()
