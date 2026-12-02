import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from benchmarks import phase6_zod_evaluate as mod
from benchmarks.real_repo_benchmark import DatasetError

class Phase6Tests(unittest.TestCase):
    def test_distinct_description_queries(self):
        self.assertEqual(len(mod.BUGS), 2)
        self.assertTrue(all(x[3] != 'error' and len(x[3]) <= 100 for x in mod.BUGS))
        self.assertEqual({x[2] for x in mod.BUGS}, {'packages/zod/src/v4/locales/lt.ts', 'packages/zod/src/v4/locales/hy.ts'})

    def test_fixed_commit_and_evidence(self):
        self.assertEqual(len(mod.FIX), 40)
        self.assertTrue(all(x[1].startswith('https://github.com/colinhacks/zod/issues/') for x in mod.BUGS))

    def test_prepare_pending_only(self):
        with TemporaryDirectory() as d:
            root=Path(d); (root/'zod').mkdir(); out=root/'reviews'
            with patch.object(mod, 'inspect_case', return_value={'review_status':'pending'}) as inspection:
                names=mod._drafts(root,out)
            self.assertEqual(len(names), 2)
            self.assertEqual(inspection.call_count, 2)
            self.assertTrue(all('"review_status": "pending"' in p.read_text() for p in names))
            with self.assertRaises(DatasetError):
                mod._drafts(root,out)

    def test_refuses_external_review_directory(self):
        with TemporaryDirectory() as d:
            root=Path(d)/'root';root.mkdir()
            with self.assertRaises(DatasetError):
                mod._score(root,Path(d)/'outside',root/'res')

    def test_refuses_existing_result_directory(self):
        with TemporaryDirectory() as d:
            root=Path(d); reviews=root/'reviews'; reviews.mkdir()
            result=root/'results';result.mkdir(); (result/'old').write_text('keep')
            with self.assertRaises(DatasetError):
                mod._score(root,reviews,result)

    def test_score_does_not_bypass_review(self):
        with TemporaryDirectory() as d:
            root=Path(d); reviews=root/'reviews';reviews.mkdir()
            for cid,*_ in mod.BUGS:
                (reviews/f'{cid}.review.json').write_text('{"review_status":"pending"}')
            with patch.object(mod, 'finalize', side_effect=DatasetError('Case requires explicit curator approval')) as f:
                with self.assertRaises(DatasetError):
                    mod._score(root,reviews,root/'out')
                self.assertEqual(f.call_count,1)
            self.assertFalse((root/'out').exists())

if __name__ == '__main__': unittest.main()
