import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from benchmarks.phase3_curator import DatasetError, inspect_case, finalize


def git(repo, *args):
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
    return p.stdout.strip()


class Phase3CuratorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / 'project'
        self.repo.mkdir()
        git(self.repo, 'init', '-q')
        git(self.repo, 'config', 'user.name', 'Bench Test')
        git(self.repo, 'config', 'user.email', 'bench@example.invalid')
        (self.repo / 'src').mkdir()
        source = self.repo / 'src' / 'payment.ts'
        source.write_text('export function chargeCard() { return 2; }\n', encoding='utf8')
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-qm', 'buggy')
        self.bug = git(self.repo, 'rev-parse', 'HEAD')
        index = [{'path': 'src/payment.ts', 'sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                  'symbols': [{'name': 'chargeCard', 'kind': 'function', 'line': 1}]}]
        (self.root / 'index.json').write_text(json.dumps(index), encoding='utf8')
        source.write_text('export function chargeCard() { return 1; }\n', encoding='utf8')
        git(self.repo, 'add', '.')
        git(self.repo, 'commit', '-qm', 'fix: charge bug')
        self.fix = git(self.repo, 'rev-parse', 'HEAD')
        git(self.repo, 'checkout', '-q', self.bug)

    def inspect(self, **kw):
        args = dict(root=self.root, checkout='project', index='index.json', repo_id='test',
                    case_id='case-1', fix_commit=self.fix, issue_url='https://github.com/example/project/issues/1',
                    query='chargeCard', expected_path='src/payment.ts', expected_symbol='chargeCard')
        args.update(kw)
        return inspect_case(**args)

    def test_pending_draft_has_verified_pinned_parent(self):
        d = self.inspect()
        self.assertEqual(d['review_status'], 'pending')
        self.assertEqual(d['dataset']['repositories'][0]['commit'], self.bug)
        self.assertIn('src/payment.ts', d['changed_ts_paths'])

    def test_not_approved_refused(self):
        with self.assertRaises(DatasetError):
            finalize(self.inspect(), self.root)

    def test_approved_note_required(self):
        d = self.inspect()
        d['review_status'] = 'approved'
        with self.assertRaises(DatasetError):
            finalize(d, self.root)

    def test_approved_attestation(self):
        d = self.inspect()
        d['review_status'] = 'approved'
        d['review_note'] = 'Reviewed issue and fix diff; inspected modified chargeCard implementation.'
        dataset, attestation = finalize(d, self.root)
        self.assertEqual(dataset['cases'][0]['expected_symbol'], 'chargeCard')
        self.assertEqual(attestation['review_status'], 'human_attested_not_independently_verified')

    def test_changed_dataset_rejected(self):
        d = self.inspect()
        d['review_status'] = 'approved'
        d['review_note'] = 'Reviewed issue and fix diff; inspected modified chargeCard implementation.'
        d['dataset']['cases'][0]['query'] = 'different'
        with self.assertRaises(DatasetError):
            finalize(d, self.root)

    def test_wrong_head_rejected(self):
        git(self.repo, 'checkout', '-q', self.fix)
        with self.assertRaises(DatasetError):
            self.inspect()

    def test_non_changed_file_rejected(self):
        with self.assertRaises(DatasetError):
            self.inspect(expected_path='src/other.ts')

    def test_untrusted_url_rejected(self):
        with self.assertRaises(DatasetError):
            self.inspect(issue_url='https://github.com.evil.example/a/b/issues/3')

    def test_invalid_commit_rejected(self):
        with self.assertRaises(DatasetError):
            self.inspect(fix_commit='main')

    def test_index_stale_rejected(self):
        p = self.repo / 'src' / 'payment.ts'
        p.write_text('export function chargeCard() { return 999; }\n', encoding='utf8')
        with self.assertRaises(DatasetError):
            self.inspect()


if __name__ == '__main__':
    unittest.main()
