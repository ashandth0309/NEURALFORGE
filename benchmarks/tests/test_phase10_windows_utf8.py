"""Regression: Node output must remain UTF-8 on Windows cp1252 consoles."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from benchmarks.phase10_ast_retrieval import ast_corpus, DatasetError

class WindowsUtf8RegressionTests(unittest.TestCase):
    def test_utf8_unicode_with_binary_subprocess(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'x.ts').write_text('const value = "Սխալ";', encoding='utf-8')
            records = [{'path': 'x.ts', 'symbols': []}]
            doc = [{'path': 'x.ts', 'symbols': [], 'aliases': ['Հայերեն'], 'source_tokens': {}}]
            completed = subprocess.CompletedProcess(['node'], 0, json.dumps(doc, ensure_ascii=False).encode('utf-8'), b'')
            with patch('benchmarks.phase10_ast_retrieval.subprocess.run', return_value=completed) as mock_run:
                output = ast_corpus(records, root)
            kwargs = mock_run.call_args.kwargs
            self.assertIsInstance(kwargs['input'], bytes)
            self.assertNotIn('text', kwargs)
            self.assertEqual(output[0]['aliases'], ['Հայերեն'])

    def test_invalid_utf8_does_not_crash_reader_thread(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'x.ts').write_text('const x = 1;',encoding='utf-8')
            completed = subprocess.CompletedProcess(['node'],0,b'\x90',b'')
            with patch('benchmarks.phase10_ast_retrieval.subprocess.run', return_value=completed):
                with self.assertRaisesRegex(DatasetError, 'invalid UTF-8 JSON'):
                    ast_corpus([{'path':'x.ts','symbols':[]}],root)

if __name__ == '__main__': unittest.main()
