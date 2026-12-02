import collections
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from benchmarks.phase10_ast_retrieval import ast_corpus, rank_two_stage, DatasetError, SCRIPT


class ASTTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ast_extracts_full_variable_initializer_and_line(self):
        code = 'const error = () => {\n return `bad ${undefined}`;\n};\nconst other = 9;'
        p = self.root/'test.ts'
        p.write_text(code, encoding='utf-8')
        import hashlib
        index = [{'path':'test.ts','sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
                  'symbols':[{'name':'error','kind':'variable','line':1}, {'name':'other','kind':'variable','line':4}]}]
        if not shutil.which('node'):
            self.skipTest('node not installed')
        with patch.dict(os.environ, {'NODE_PATH': os.environ.get('NODE_PATH', '/opt/nvm/versions/node/v22.16.0/lib/node_modules')}, clear=False):
            doc=ast_corpus(index,self.root)
        self.assertIn('undefined',doc[0]['symbols'][0]['text_tokens'])
        self.assertNotIn('undefined',doc[0]['symbols'][1]['text_tokens'])

    def test_general_locale_alias(self):
        if not shutil.which('node'):
            self.skipTest('node not installed')
        env={**os.environ, 'NODE_PATH':os.environ.get('NODE_PATH','/opt/nvm/versions/node/v22.16.0/lib/node_modules')}
        p=subprocess.run(['node',str(SCRIPT)],input='[{"path":"src/locales/hy.ts","source":"const x = 1;"},{"path":"src/locales/lt.ts","source":"const x = 1;"}]',text=True,capture_output=True,env=env)
        self.assertEqual(p.returncode,0,p.stderr)
        import json
        names=[d['aliases'] for d in json.loads(p.stdout)]
        self.assertIn('Armenian',names[0]);self.assertIn('Lithuanian',names[1])

    def test_file_first_ranks_generic_locale_for_query(self):
        def doc(path,aliases,source,name):
            return {'path':path,'aliases':aliases,'path_tokens':set(),
                    'aliases_tokens':set(t.lower() for t in aliases),
                    'source_tokens':collections.Counter(source.split()),
                    'symbols':[{'name':name,'kind':'variable','line':1,'text_tokens':collections.Counter(source.split())}]}
        corpus=[doc('x/date.test.ts',[], 'number date undefined', 'date'),
                doc('src/locales/lt.ts',['Lithuanian'],'number undefined','error')]
        rows=rank_two_stage(corpus,'Lithuanian validation messages append undefined for number and date limits')
        self.assertEqual((rows[0]['path'],rows[0]['name']),('src/locales/lt.ts','error'))

    def test_no_labels_or_fixes_in_ranker_api(self):
        import inspect
        self.assertNotIn('expected_path',inspect.signature(rank_two_stage).parameters)
        self.assertNotIn('fix_commit',inspect.signature(rank_two_stage).parameters)

    def test_no_overwriting_on_existing_output(self):
        from benchmarks.phase10_ast_retrieval import run
        ds=self.root/'dataset.json';ds.write_text('{}')
        existing=self.root/'out';existing.mkdir()
        with self.assertRaises(DatasetError):run(self.root,ds,existing)

    def test_bad_query_and_limit_rejected(self):
        for q in ['', 'x'*101]:
            with self.assertRaises(ValueError):rank_two_stage([],q)
        for n in [0,101,True]:
            with self.assertRaises(ValueError):rank_two_stage([], 'foo',file_limit=n)

    def test_parser_does_not_execute_source(self):
        if not shutil.which('node'): self.skipTest('node not installed')
        # If executed, would create a file; parsing must not run it.
        marker=self.root/'EXECUTED'
        import json
        code=f'require("fs").writeFileSync({json.dumps(str(marker))},"bad")'
        env={**os.environ,'NODE_PATH':os.environ.get('NODE_PATH','/opt/nvm/versions/node/v22.16.0/lib/node_modules')}
        p=subprocess.run(['node',str(SCRIPT)],input=json.dumps([{'path':'x.ts','source':code}]),capture_output=True,text=True,env=env)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertFalse(marker.exists())

    def test_deterministic(self):
        corpus=[{'path':'a.ts','aliases':[], 'path_tokens':set(['foo']), 'aliases_tokens':set(),
                 'source_tokens':collections.Counter({'foo':1}),
                 'symbols':[{'name':'bar','kind':'variable','line':1,'text_tokens':collections.Counter({'foo':1})}]}]
        self.assertEqual(rank_two_stage(corpus,'foo'), rank_two_stage(corpus,'foo'))

if __name__=='__main__':unittest.main()
