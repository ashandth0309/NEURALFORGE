import unittest
from benchmarks.tests import test_phase3_curator as fixture
from benchmarks.phase4_candidates import discover
from benchmarks.real_repo_benchmark import DatasetError


class Phase4CandidateTests(unittest.TestCase):
    setUp = fixture.Phase3CuratorTests.setUp

    def suggest(self, **kw):
        arguments = {'allowed_root': self.root, 'checkout':'project', 'index':'index.json', 'fix_commit':self.fix, 'issue_url':'https://github.com/example/project/issues/1'}
        arguments.update(kw)
        return discover(**arguments)

    def test_finds_changed_file_and_symbol(self):
        result = self.suggest()
        self.assertEqual(result['status'], 'candidate_only_unreviewed')
        self.assertEqual(result['indexed_candidates'], [{'path':'src/payment.ts', 'symbols':['chargeCard']}])
        self.assertEqual(result['buggy_parent'], self.bug)

    def test_fix_commit_must_be_pinned(self):
        with self.assertRaises(DatasetError): self.suggest(fix_commit='HEAD')

    def test_head_must_be_buggy_parent(self):
        fixture.git(self.repo, 'checkout', '-q', self.fix)
        with self.assertRaises(DatasetError): self.suggest()

    def test_rejects_evil_issue_url(self):
        with self.assertRaises(DatasetError): self.suggest(issue_url='https://github.com.evil.invalid/a/b')

    def test_rejects_dirty_source(self):
        (self.repo/'src'/'payment.ts').write_text('export function chargeCard(){return 99}', encoding='utf8')
        with self.assertRaises(DatasetError): self.suggest()

    def test_rejects_out_of_root_path(self):
        with self.assertRaises(DatasetError): self.suggest(checkout='../project')


if __name__ == '__main__': unittest.main()
