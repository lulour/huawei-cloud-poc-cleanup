import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]

def tool(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'tools'/f'{name}.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

class ToolsTests(unittest.TestCase):
    def test_summary_counts_pending_items_without_claiming_zero_cost(self):
        mod=tool('review_report')
        data={'resources':[{'kind':'ecs.servers'},{'kind':'ecs.servers'},{'kind':'obs.bucket'}],
              'errors':[{}], 'execution_failures':[{}], 'billing':{'subscriptions':[{}]}}
        out=mod.summarize(data)
        self.assertEqual(out['resources_by_kind'],{'ecs.servers':2,'obs.bucket':1})
        self.assertEqual(out['unverified_queries'],1)
        self.assertFalse(out['zero_cost_certified'])
    def test_manifest_detects_changed_missing_and_path_escape(self):
        mod=tool('check_integrity')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'file.py').write_bytes(b'original')
            manifest={'file.py':hashlib.sha256(b'original').hexdigest()}
            (root/'SHA256SUMS.json').write_text(json.dumps(manifest))
            self.assertTrue(mod.verify(root)['passed'])
            (root/'file.py').write_bytes(b'changed')
            self.assertEqual(mod.verify(root)['issues'][0]['status'],'changed')
            (root/'file.py').unlink()
            self.assertEqual(mod.verify(root)['issues'][0]['status'],'missing')
            (root/'SHA256SUMS.json').write_text(json.dumps({'../escape':'bad'}))
            self.assertEqual(mod.verify(root)['issues'][0]['status'],'outside_root')
    def test_cloud_session_rejects_apply_before_credential_prompt(self):
        mod=tool('cloud_session')
        with patch('builtins.input',side_effect=AssertionError('must not prompt')),patch('sys.stderr'):
            with self.assertRaises(SystemExit) as ex:mod.main(['apply'])
        self.assertEqual(ex.exception.code,2)
    def test_cloud_session_credentials_only_in_child_env_and_propagates_exit_code(self):
        mod=tool('cloud_session')
        with tempfile.TemporaryDirectory() as d:
            cfg=Path(d)/'config.json';cfg.write_text('{}')
            with patch('builtins.input',return_value='account-example'), \
                 patch.object(mod.getpass,'getpass',side_effect=['key-example','secret-example','']), \
                 patch.object(mod.subprocess,'run') as run,patch('builtins.print'):
                run.return_value.returncode=2
                self.assertEqual(mod.main(['plan','--config',str(cfg)]),2)
                call=run.call_args
                self.assertEqual(call.kwargs['env']['CLOUD_SDK_SK'],'secret-example')
                self.assertNotIn('secret-example',' '.join(call.args[0]))
                self.assertEqual(call.args[0][2],'plan')

if __name__=='__main__':unittest.main()
