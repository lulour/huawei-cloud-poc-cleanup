#!/usr/bin/env python3
"""Prompt for credentials locally, pass only to cleanup child processes; save none.

Commands:
  plan | audit          read-only
  apply                 requires a valid EXECUTION acceptance bound to plan.json
  guided                one session (credentials typed once): plan -> review ->
                        execution acceptance -> apply -> audit
"""
import argparse
import getpass
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from i18n import normalize, tr  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

MSG = {
    "pt-BR": {
        "account": "Account ID da conta exclusiva de PoC: ",
        "ak": "Access Key (oculta): ", "sk": "Secret Key (oculta): ",
        "token": "Security Token temporario (Enter se nao usar): ",
        "running": "Executando {cmd} na conta informada. Credenciais nao serao gravadas em arquivo.",
        "g_plan": "\n[1/5] Gerando plano somente leitura...",
        "g_review": "\n[2/5] Revisao do plano",
        "g_accept": "\n[3/5] Aceite de execucao",
        "g_apply": "\n[4/5] Exclusao (apply)",
        "g_audit": "\n[5/5] Auditoria somente leitura",
        "plan_failed": "Plano nao gerado (codigo {code}). Nada foi excluido.",
        "plan_other_account": "plan.json pertence a outra conta. Nada foi excluido.",
        "unverified": "O plano tem {n} consulta(s) nao verificada(s). Executar limpeza PARCIAL explicita? (s/N): ",
        "stopped": "Encerramento guiado interrompido antes de qualquer exclusao.",
        "early": "Hoje ({today}) e antes da data programada ({date}). Antecipar o encerramento? (s/N): ",
        "targets": "Alvos: {n}. Revise a lista completa no menu (passo 11) se necessario.",
        "mark_done": "Marcar o encerramento agendado como concluido (interrompe os alertas)? (s/N): ",
        "marked": "Agendamento marcado como concluido.",
        "summary": "Resultado: apply={apply}, audit={audit}. Relatorios em reports/.",
    },
    "en": {
        "account": "Account ID of the dedicated PoC account: ",
        "ak": "Access Key (hidden): ", "sk": "Secret Key (hidden): ",
        "token": "Temporary Security Token (Enter if not used): ",
        "running": "Running {cmd} on the given account. Credentials will not be written to any file.",
        "g_plan": "\n[1/5] Generating read-only plan...",
        "g_review": "\n[2/5] Plan review",
        "g_accept": "\n[3/5] Execution acceptance",
        "g_apply": "\n[4/5] Deletion (apply)",
        "g_audit": "\n[5/5] Read-only audit",
        "plan_failed": "Plan not generated (code {code}). Nothing was deleted.",
        "plan_other_account": "plan.json belongs to another account. Nothing was deleted.",
        "unverified": "The plan has {n} unverified query(ies). Run an explicit PARTIAL teardown? (y/N): ",
        "stopped": "Guided teardown stopped before any deletion.",
        "early": "Today ({today}) is before the scheduled date ({date}). Run the teardown early? (y/N): ",
        "targets": "Targets: {n}. Review the full list in the menu (step 11) if needed.",
        "mark_done": "Mark the scheduled teardown as completed (stops the alerts)? (y/N): ",
        "marked": "Schedule marked as completed.",
        "summary": "Result: apply={apply}, audit={audit}. Reports in reports/.",
    },
}


def yes(answer):
    return answer.strip().lower() in ("s", "sim", "y", "yes")


def prompt_credentials(lang):
    account = input(tr(MSG, lang, "account")).strip()
    ak = getpass.getpass(tr(MSG, lang, "ak")).strip()
    sk = getpass.getpass(tr(MSG, lang, "sk")).strip()
    token = getpass.getpass(tr(MSG, lang, "token")).strip()
    return account, ak, sk, token


def child_env(account, ak, sk, token):
    env = os.environ.copy()
    env.update(HUAWEICLOUD_DOMAIN_ID=account, CLOUD_SDK_AK=ak, CLOUD_SDK_SK=sk)
    env.pop("CLOUD_SDK_SECURITY_TOKEN", None)
    if token:
        env["CLOUD_SDK_SECURITY_TOKEN"] = token
    return env


def engine(command, args, env, extra=()):
    cmd = [sys.executable, str(ROOT / "cleanup.py"), command, "--config", args.config,
           "--plan", args.plan, "--output-dir", args.output_dir, *extra]
    return subprocess.run(cmd, env=env, check=False).returncode


def guided(args, parser, lang, account, env):
    import acceptance
    import poc_schedule
    import review_report
    schedule = acceptance.load_optional_schedule()
    print(tr(MSG, lang, "g_plan"), flush=True)
    code = engine("plan", args, env)
    if code not in (0, 2) or not Path(args.plan).is_file():
        print(tr(MSG, lang, "plan_failed", code=code))
        return code or 1
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    if plan.get("domain_id") != account:
        print(tr(MSG, lang, "plan_other_account"))
        return 1
    print(tr(MSG, lang, "g_review"))
    print(json.dumps(review_report.summarize(plan), indent=2, ensure_ascii=False))
    print(tr(MSG, lang, "targets", n=len(plan.get("resources", []))))
    extra = []
    if plan.get("errors"):
        if not yes(input(tr(MSG, lang, "unverified", n=len(plan["errors"])))):
            print(tr(MSG, lang, "stopped"))
            return 2
        extra.append("--allow-incomplete-inventory")
    if schedule:
        today = poc_schedule.today_for(schedule)
        if today.isoformat() < schedule["execution_date"] and not yes(
                input(tr(MSG, lang, "early", today=today, date=schedule["execution_date"]))):
            print(tr(MSG, lang, "stopped"))
            return 2
    print(tr(MSG, lang, "g_accept"))
    try:
        acceptance.interactive("execution", lang, schedule=schedule, plan=plan)
    except acceptance.AcceptanceError as exc:
        print(exc)
        print(tr(MSG, lang, "stopped"))
        return 2
    print(tr(MSG, lang, "g_apply"), flush=True)
    apply_code = engine("apply", args, env, ["--confirm-domain", account, "--acknowledge-data-loss", *extra])
    print(tr(MSG, lang, "g_audit"), flush=True)
    audit_code = engine("audit", args, env)
    print(tr(MSG, lang, "summary", apply=apply_code, audit=audit_code))
    if schedule and yes(input(tr(MSG, lang, "mark_done"))):
        poc_schedule.mark_completed(schedule, f"guided teardown apply={apply_code} audit={audit_code}")
        print(tr(MSG, lang, "marked"))
    return apply_code if apply_code != 0 else audit_code


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['plan', 'audit', 'apply', 'guided'])
    parser.add_argument('--config', default='config.json')
    parser.add_argument('--plan', default='plan.json')
    parser.add_argument('--output-dir', default='reports')
    parser.add_argument('--confirm-domain')
    parser.add_argument('--acknowledge-data-loss', action='store_true')
    parser.add_argument('--allow-incomplete-inventory', action='store_true')
    parser.add_argument('--lang')
    args = parser.parse_args(argv)
    lang = normalize(args.lang or os.environ.get('POC_LANG'))
    if args.command == 'apply' and (not args.confirm_domain or not args.acknowledge_data_loss):
        parser.error('apply exige --confirm-domain ACCOUNT_ID --acknowledge-data-loss')
    if not Path(args.config).is_file():
        parser.error('Arquivo de configuracao nao encontrado: copie config.example.json para config.json.')
    if args.command == 'apply':
        import acceptance
        try:
            acceptance.require_execution(args.confirm_domain, args.plan)
        except (acceptance.AcceptanceError, OSError, ValueError) as exc:
            parser.error(f'Aceite de execucao ausente / execution acceptance missing: {exc}')
    account, ak, sk, token = prompt_credentials(lang)
    if not account:
        parser.error('Account ID vazio.')
    if args.command == 'apply' and args.confirm_domain != account:
        parser.error('Account ID digitado difere de --confirm-domain.')
    if not ak or not sk:
        parser.error('AK/SK vazios.')
    env = child_env(account, ak, sk, token)
    print(tr(MSG, lang, "running", cmd=args.command), flush=True)
    if args.command == 'guided':
        return guided(args, parser, lang, account, env)
    extra = []
    if args.command == 'apply':
        extra += ['--confirm-domain', args.confirm_domain, '--acknowledge-data-loss']
    if args.allow_incomplete_inventory:
        extra += ['--allow-incomplete-inventory']
    return engine(args.command, args, env, extra)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print('\nSessao interrompida.', file=sys.stderr)
        sys.exit(130)
