#!/usr/bin/env python3
"""Offline tests and SDK schema checks. Blocks sockets; never uses real credentials."""
from pathlib import Path
import contextlib
import io
import json
import os
import socket
import sys
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def main():
    out = ROOT / 'reports' / ('offline_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ'))
    out.mkdir(parents=True, mode=0o700)
    log = io.StringIO()
    credentials = ('CLOUD_SDK_AK','CLOUD_SDK_SK','CLOUD_SDK_SECURITY_TOKEN','HUAWEICLOUD_DOMAIN_ID')
    clean_env = {k:v for k,v in os.environ.items() if k not in credentials}
    def denied(*args, **kwargs):
        raise RuntimeError('OFFLINE_TEST: network connection blocked')
    try:
        with patch.dict(os.environ, clean_env, clear=True), \
             patch.object(socket.socket, 'connect', denied), \
             patch.object(socket.socket, 'connect_ex', denied), \
             patch.object(socket, 'create_connection', denied), \
             contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            import cleanup
            suite = unittest.defaultTestLoader.discover(str(ROOT/'tests'), pattern='test_*.py')
            result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
            schemas_code = cleanup.selfcheck()
        summary = {'created_at':datetime.now(timezone.utc).isoformat(),
                   'network_connections_blocked':True,'uses_real_credentials':False,
                   'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
                   'skipped':len(result.skipped),'sdk_selfcheck_exit_code':schemas_code,
                   'passed':result.wasSuccessful() and schemas_code==0}
    except Exception as exc:
        summary = {'passed':False, 'exception':type(exc).__name__,
                   'network_connections_blocked':True, 'uses_real_credentials':False}
        log.write('\nFalha ao preparar verificacao local. Confira as dependencias instaladas.\n')
    (out/'local_validation.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    (out/'local_validation.log').write_text(log.getvalue(),encoding='utf-8')
    print(log.getvalue())
    print(json.dumps({'summary':summary,'output_dir':str(out)},ensure_ascii=False))
    return 0 if summary['passed'] else 1

if __name__=='__main__':sys.exit(main())
