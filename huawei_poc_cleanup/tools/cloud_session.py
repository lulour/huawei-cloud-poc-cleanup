#!/usr/bin/env python3
"""Prompt for credentials locally, pass only to cleanup child process; save none."""
import argparse
import getpass
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['plan','audit','apply'])
    parser.add_argument('--config',default='config.json')
    parser.add_argument('--plan',default='plan.json')
    parser.add_argument('--output-dir',default='reports')
    parser.add_argument('--confirm-domain')
    parser.add_argument('--acknowledge-data-loss',action='store_true')
    parser.add_argument('--allow-incomplete-inventory',action='store_true')
    args=parser.parse_args(argv)
    if args.command=='apply' and (not args.confirm_domain or not args.acknowledge_data_loss):
        parser.error('apply exige --confirm-domain ACCOUNT_ID --acknowledge-data-loss')
    if not Path(args.config).is_file():
        parser.error('Arquivo de configuracao nao encontrado: copie config.example.json para config.json.')
    account=input('Account ID da conta exclusiva de PoC: ').strip()
    if not account:
        parser.error('Account ID vazio.')
    if args.command=='apply' and args.confirm_domain!=account:
        parser.error('Account ID digitado difere de --confirm-domain.')
    ak=getpass.getpass('Access Key (oculta): ').strip()
    sk=getpass.getpass('Secret Key (oculta): ').strip()
    token=getpass.getpass('Security Token temporario (Enter se nao usar): ').strip()
    if not ak or not sk:
        parser.error('AK/SK vazios.')
    env=os.environ.copy()
    env.update(HUAWEICLOUD_DOMAIN_ID=account,CLOUD_SDK_AK=ak,CLOUD_SDK_SK=sk)
    env.pop('CLOUD_SDK_SECURITY_TOKEN',None)
    if token:env['CLOUD_SDK_SECURITY_TOKEN']=token
    cmd=[sys.executable,str(ROOT/'cleanup.py'),args.command,'--config',args.config,
         '--plan',args.plan,'--output-dir',args.output_dir]
    if args.command=='apply':
        cmd+=['--confirm-domain',args.confirm_domain,'--acknowledge-data-loss']
    if args.allow_incomplete_inventory:cmd+=['--allow-incomplete-inventory']
    print('Executando',args.command,'na conta informada. Credenciais nao serao gravadas em arquivo.',flush=True)
    return subprocess.run(cmd,env=env,check=False).returncode

if __name__=='__main__':
    try:sys.exit(main())
    except (KeyboardInterrupt,EOFError):
        print('\nSessao interrompida.',file=sys.stderr);sys.exit(130)
