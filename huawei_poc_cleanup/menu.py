#!/usr/bin/env python3
"""Interactive step menu for the Huawei Cloud PoC teardown kit (pt-BR / en).

The menu orchestrates the existing helpers (tools/*.py and cleanup.py). It never
asks for or stores AK/SK: plan/apply/audit/guided go through tools/cloud_session.py.

Usage:
  python menu.py [--lang pt-BR|en]      interactive menu
  python menu.py --list                 list steps and recorded status
  python menu.py --run 1,3-4            run non-destructive, non-interactive steps
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import getpass
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import acceptance  # noqa: E402
import notify  # noqa: E402
import poc_schedule  # noqa: E402
from i18n import normalize, tr  # noqa: E402

STATE_FILE = ROOT / "reports" / "menu_state.json"
PY = sys.executable
LANG = normalize(os.environ.get("POC_LANG"))

MSG = {
    "pt-BR": {
        "title": "Huawei Cloud PoC Cleanup — passos",
        "legend": "☁ acessa a nuvem (pede credenciais ocultas)   [✓] ok  [✗] falhou  [-] cancelado",
        "prompt": "Selecione um passo (ex.: 3), vários (1,3-4), 'i' idioma/language, 'l' limpar status, 'q' sair.",
        "destructive": "  ⚠ DESTRUTIVO",
        "s1": "Verificar integridade do pacote (SHA-256)",
        "s2": "Instalar dependências (requirements.txt)",
        "s3": "Testes locais + selfcheck (rede bloqueada)",
        "s4": "Praticar leitura com relatório fictício",
        "s5": "Criar config.json e escolher tratamento de assinaturas",
        "s6": "Agendar encerramento: datas, alertas, destinatários e SMTP",
        "s7": "Exibir disclaimer e registrar aceite do agendamento",
        "s8": "Agendador diário do sistema: instalar, remover, e-mail de teste",
        "s9": "Status do agendamento: alertas pendentes e marcar concluído",
        "s10": "Gerar plano — inventário somente leitura",
        "s11": "Revisar plano e pré-verificar bloqueios do apply",
        "s12": "EXCLUSÃO manual (aceite de execução + apply)",
        "s13": "ENCERRAMENTO GUIADO: plano → revisão → aceite → apply → auditoria",
        "s14": "Auditoria pós-execução — somente leitura",
        "s15": "Resumir o relatório mais recente",
        "s16": "MaaS: testar bloqueio pre-request Postman (opcional)",
        "step": "Passo {n}: {title}",
        "cancelled": "Cancelado: {msg}",
        "interrupted": "Interrompido.",
        "exit": "Código de saída {code}: {meaning}",
        "ok": "sucesso", "fail": "falhou; consulte a saída acima",
        "exit0": "concluído sem pendências nas consultas executadas (não certifica custo zero)",
        "exit1": "erro fatal de configuração, conta, plano ou execução inicial",
        "exit2": "pendências ou uso recusado (consultas não verificadas, recursos, assinaturas, falhas, aceite ausente)",
        "exit130": "interrompido pelo usuário",
        "only_interactive": "Este passo só pode ser executado pelo menu interativo.",
        "seq_stop": "Sequência interrompida: corrija este passo antes de seguir.",
        "next": "\nPasso concluído. Enter para o próximo passo...",
        "back": "\nEnter para voltar ao menu...",
        "invalid": "Seleção inválida: {msg}",
        "no_venv": "Aviso: este Python não está em um ambiente virtual (.venv).",
        "venv_hint": "Recomendado: 'python3 -m venv .venv' e rode o menu com o Python do .venv.",
        "install_anyway": "Instalar mesmo assim neste Python?",
        "install_cancel": "Instalação cancelada.",
        "missing": "{path} não encontrado. {hint}",
        "hint_cfg": "Execute o passo 5 primeiro.",
        "hint_plan": "Execute o passo 10 primeiro.",
        "hint_sched": "Execute o passo 6 primeiro.",
        "cfg_exists": "config.json já existe (subscription_action={mode}).",
        "overwrite": "Sobrescrever a partir do exemplo?",
        "kept": "{file} mantido sem alterações.",
        "subs_title": "Tratamento das assinaturas no apply:",
        "m_report": "apenas lista assinaturas (recomendado no primeiro teste)",
        "m_renew": "cancela somente a renovação automática",
        "m_unsub": "cancelamento contratual completo — DESTRUTIVO",
        "choose": "Escolha", "bad_option": "Opção inválida.",
        "unsub_confirm": "unsubscribe pode liberar instâncias/dados e gerar taxas. Confirmar este modo?",
        "unsub_no": "Modo unsubscribe não confirmado.",
        "cfg_saved": "config.json gravado com subscription_action={mode}.",
        "plan_stale": "Aviso: o plan.json existente foi gerado com outra configuração; gere um novo plano (passo 10).",
        "sched_intro": "Agendamento do encerramento. Enter mantém o valor sugerido entre colchetes.",
        "q_lang": "Idioma dos e-mails e do aceite (pt-BR/en)",
        "q_tz": "Fuso horário IANA (ex.: America/Sao_Paulo)",
        "q_company": "Empresa do cliente",
        "q_account": "Account ID da conta PoC (não é o Project ID)",
        "q_start": "Início da PoC (AAAA-MM-DD)",
        "q_end": "Data programada de encerramento (AAAA-MM-DD)",
        "q_alerts": "Avisos: quantos dias antes (ex.: 3 ou 7,3,1)",
        "q_overdue": "Lembrete após a data a cada N dias (0 desativa)",
        "q_time": "Horário diário do agendador (HH:MM, horário da máquina)",
        "q_customer": "E-mails do cliente (separados por vírgula)",
        "q_partner": "E-mails do parceiro (separados por vírgula)",
        "q_support": "E-mails do time de atendimento (separados por vírgula)",
        "q_smtp_host": "Servidor SMTP (ex.: smtp.office365.com, smtp.gmail.com)",
        "q_smtp_port": "Porta SMTP",
        "q_smtp_sec": "Segurança SMTP (starttls/ssl)",
        "q_smtp_user": "Usuário SMTP (Enter se o servidor não exigir login)",
        "q_smtp_from": "Remetente (From)",
        "q_smtp_pass": "Senha SMTP/senha de app (oculta; Enter mantém a atual)",
        "pass_where": "A senha será gravada em secrets/smtp_password (permissão 0600) para o agendador "
                      "enviar alertas sem você. Alternativa: variável POC_SMTP_PASSWORD.",
        "pass_save": "Gravar a senha nesse arquivo?",
        "pass_saved": "Senha gravada em {path}.",
        "sched_error": "Agendamento inválido: {msg}",
        "sched_saved": "schedule.json gravado. Encerramento em {date}; avisos em {alerts}.",
        "date_changed": "A data mudou: será necessário um novo aceite (passo 7).",
        "accept_now": "Exibir o disclaimer e registrar o aceite do agendamento agora?",
        "reinstall": "O agendador do sistema está instalado. Atualizar com o novo horário?",
        "sched_menu": "  1) Instalar/atualizar agendador diário\n  2) Remover agendador\n  3) Enviar e-mail de teste\n"
                      "  4) Simular o próximo alerta (sem enviar)",
        "cron_note": "Linux/macOS usam crontab; Windows usa o Agendador de Tarefas. A máquina precisa estar ligada "
                     "no horário; se estiver desligada, o próximo disparo (ou a abertura do menu) envia o aviso pendente.",
        "installed": "Agendador instalado: {state}",
        "yes": "sim", "no": "não",
        "status_line": "Agendamento: {company} | conta {account} | encerramento {date} | fase: {phase} | "
                       "dias restantes: {days} | agendador: {inst}",
        "phase_scheduled": "agendado", "phase_alert": "período de alerta", "phase_due": "HOJE",
        "phase_overdue": "ATRASADO", "phase_completed": "concluído",
        "pending": "Aviso pendente: {kind}. Enviar agora por e-mail?",
        "nothing_pending": "Nenhum aviso pendente.",
        "mark_done": "Marcar o encerramento como concluído (interrompe os alertas)?",
        "marked": "Marcado como concluído.",
        "no_sched": "Sem agendamento configurado (passo 6).",
        "acc_ok": "Aceite do agendamento: registrado em {when} por {name}.",
        "acc_missing": "Aceite do agendamento: PENDENTE.",
        "disclaimer_notice": "AVISO: este kit EXCLUI permanentemente recursos e dados da conta PoC. "
                             "O uso exige aceite do termo (passo 7) e novo aceite antes da exclusão.",
        "show_disclaimer": "Ainda não há aceite registrado para este agendamento. Exibir o termo e registrar agora?",
        "gen_plan": "Somente leitura: consulta a nuvem e grava plan.json e reports/. Nenhuma exclusão é enviada.\n"
                    "Interrompa pipelines/integrações que criam recursos antes de continuar.",
        "gen_plan_q": "Gerar o plano agora?", "plan_not": "Plano não gerado.",
        "precheck": "\nPré-verificação local do plano:",
        "list_targets": "Listar os {n} alvo(s) do plano?",
        "no_edit": "\nNão edite plan.json: o hash de integridade rejeita alterações.",
        "f_age": "idade do plano: {age:.1f} h de {max} h permitidas",
        "f_expired": "plano vencido ({age:.1f} h > {max} h): gere outro plano",
        "f_created": "created_at ausente ou inválido",
        "f_version": "plano da versão {plan}, motor {engine}: gere outro plano",
        "f_version_unk": "não foi possível conferir a versão do motor ({err})",
        "f_subs": "subscription_action do plano difere do config.json: gere outro plano",
        "f_unverified": "{n} consulta(s) não verificada(s): apply será recusado sem --allow-incomplete-inventory",
        "f_kinds": "tipos não verificados: {kinds}",
        "f_account": "Account ID do plano difere do agendamento ({sched})",
        "cannot_apply": "Plano não pode ser aplicado: {msg}",
        "banner": "EXCLUSÃO PERMANENTE de recursos e dados na conta PoC.",
        "banner2": "Alvos no plano: {n} | assinaturas: {subs} | não há rollback.",
        "banner3": "Use somente em conta integralmente descartável. Execute fora de uma ECS da própria conta.",
        "has_unverified": "O plano tem {n} consulta(s) não verificada(s).",
        "partial": "Executar limpeza PARCIAL explícita (--allow-incomplete-inventory)?",
        "fix_first": "Corrija permissões/endpoints e gere outro plano.",
        "early": "Hoje ({today}) é antes da data programada ({date}). Antecipar o encerramento?",
        "early_no": "Encerramento mantido para a data programada.",
        "audit_ro": "Somente leitura: consulta o que permaneceu na conta.",
        "guided_intro": "Fluxo completo em uma única sessão: as credenciais são digitadas uma vez e não são gravadas.",
        "guided_q": "Iniciar o encerramento guiado?",
        "no_report": "Nenhum reports/<execução>/report.json encontrado. Execute plan, apply ou audit.",
        "latest": "Relatório mais recente: {path}",
        "result": "Resultado: {r}",
        "no_node": "Node.js não encontrado no PATH; este passo é opcional.",
        "lang_set": "Idioma: {lang}",
    },
    "en": {
        "title": "Huawei Cloud PoC Cleanup — steps",
        "legend": "☁ reaches the cloud (asks hidden credentials)   [✓] ok  [✗] failed  [-] cancelled",
        "prompt": "Select a step (e.g. 3), several (1,3-4), 'i' idioma/language, 'l' clear status, 'q' quit.",
        "destructive": "  ⚠ DESTRUCTIVE",
        "s1": "Verify package integrity (SHA-256)",
        "s2": "Install dependencies (requirements.txt)",
        "s3": "Local tests + selfcheck (network blocked)",
        "s4": "Practice reading a fictitious report",
        "s5": "Create config.json and choose subscription handling",
        "s6": "Schedule teardown: dates, alerts, recipients and SMTP",
        "s7": "Show disclaimer and record schedule acceptance",
        "s8": "Daily OS scheduler: install, remove, test e-mail",
        "s9": "Schedule status: pending alerts and mark completed",
        "s10": "Generate plan — read-only inventory",
        "s11": "Review plan and pre-check apply blockers",
        "s12": "Manual DELETION (execution acceptance + apply)",
        "s13": "GUIDED TEARDOWN: plan → review → acceptance → apply → audit",
        "s14": "Post-execution audit — read-only",
        "s15": "Summarize the latest report",
        "s16": "MaaS: test Postman pre-request guard (optional)",
        "step": "Step {n}: {title}",
        "cancelled": "Cancelled: {msg}",
        "interrupted": "Interrupted.",
        "exit": "Exit code {code}: {meaning}",
        "ok": "success", "fail": "failed; see the output above",
        "exit0": "finished with no pending items in the executed queries (does not certify zero cost)",
        "exit1": "fatal configuration, account, plan or startup error",
        "exit2": "pending items or refused usage (unverified queries, resources, subscriptions, failures, missing acceptance)",
        "exit130": "interrupted by the user",
        "only_interactive": "This step can only run from the interactive menu.",
        "seq_stop": "Sequence stopped: fix this step before moving on.",
        "next": "\nStep finished. Press Enter for the next step...",
        "back": "\nPress Enter to return to the menu...",
        "invalid": "Invalid selection: {msg}",
        "no_venv": "Warning: this Python is not inside a virtual environment (.venv).",
        "venv_hint": "Recommended: 'python3 -m venv .venv' and run the menu with the .venv Python.",
        "install_anyway": "Install into this Python anyway?",
        "install_cancel": "Installation cancelled.",
        "missing": "{path} not found. {hint}",
        "hint_cfg": "Run step 5 first.",
        "hint_plan": "Run step 10 first.",
        "hint_sched": "Run step 6 first.",
        "cfg_exists": "config.json already exists (subscription_action={mode}).",
        "overwrite": "Overwrite it from the example?",
        "kept": "{file} kept unchanged.",
        "subs_title": "Subscription handling during apply:",
        "m_report": "only lists subscriptions (recommended for the first test)",
        "m_renew": "cancels auto-renewal only",
        "m_unsub": "full contractual cancellation — DESTRUCTIVE",
        "choose": "Choice", "bad_option": "Invalid option.",
        "unsub_confirm": "unsubscribe may release instances/data and incur fees. Confirm this mode?",
        "unsub_no": "unsubscribe mode not confirmed.",
        "cfg_saved": "config.json written with subscription_action={mode}.",
        "plan_stale": "Warning: the existing plan.json used another configuration; generate a new plan (step 10).",
        "sched_intro": "Teardown schedule. Press Enter to keep the suggested value in brackets.",
        "q_lang": "Language of e-mails and acceptance (pt-BR/en)",
        "q_tz": "IANA time zone (e.g. America/Sao_Paulo)",
        "q_company": "Customer company",
        "q_account": "PoC Account ID (not the Project ID)",
        "q_start": "PoC start date (YYYY-MM-DD)",
        "q_end": "Scheduled teardown date (YYYY-MM-DD)",
        "q_alerts": "Alerts: how many days before (e.g. 3 or 7,3,1)",
        "q_overdue": "Reminder after the date every N days (0 disables)",
        "q_time": "Daily scheduler time (HH:MM, machine time)",
        "q_customer": "Customer e-mails (comma-separated)",
        "q_partner": "Partner e-mails (comma-separated)",
        "q_support": "Support team e-mails (comma-separated)",
        "q_smtp_host": "SMTP server (e.g. smtp.office365.com, smtp.gmail.com)",
        "q_smtp_port": "SMTP port",
        "q_smtp_sec": "SMTP security (starttls/ssl)",
        "q_smtp_user": "SMTP user (Enter if the server needs no login)",
        "q_smtp_from": "Sender (From)",
        "q_smtp_pass": "SMTP password/app password (hidden; Enter keeps the current one)",
        "pass_where": "The password will be written to secrets/smtp_password (0600 permissions) so the scheduler "
                      "can send alerts unattended. Alternative: POC_SMTP_PASSWORD environment variable.",
        "pass_save": "Write the password to that file?",
        "pass_saved": "Password written to {path}.",
        "sched_error": "Invalid schedule: {msg}",
        "sched_saved": "schedule.json written. Teardown on {date}; alerts on {alerts}.",
        "date_changed": "The date changed: a new acceptance is required (step 7).",
        "accept_now": "Show the disclaimer and record the schedule acceptance now?",
        "reinstall": "The OS scheduler is installed. Update it with the new time?",
        "sched_menu": "  1) Install/update daily scheduler\n  2) Remove scheduler\n  3) Send test e-mail\n"
                      "  4) Simulate the next alert (no sending)",
        "cron_note": "Linux/macOS use crontab; Windows uses Task Scheduler. The machine must be on at that time; "
                     "if it is off, the next run (or opening the menu) sends the pending notice.",
        "installed": "Scheduler installed: {state}",
        "yes": "yes", "no": "no",
        "status_line": "Schedule: {company} | account {account} | teardown {date} | phase: {phase} | "
                       "days left: {days} | scheduler: {inst}",
        "phase_scheduled": "scheduled", "phase_alert": "alert window", "phase_due": "TODAY",
        "phase_overdue": "OVERDUE", "phase_completed": "completed",
        "pending": "Pending notice: {kind}. Send it by e-mail now?",
        "nothing_pending": "No pending notice.",
        "mark_done": "Mark the teardown as completed (stops the alerts)?",
        "marked": "Marked as completed.",
        "no_sched": "No schedule configured (step 6).",
        "acc_ok": "Schedule acceptance: recorded on {when} by {name}.",
        "acc_missing": "Schedule acceptance: PENDING.",
        "disclaimer_notice": "NOTICE: this kit PERMANENTLY DELETES resources and data in the PoC account. "
                             "Use requires accepting the statement (step 7) and a new acceptance before deletion.",
        "show_disclaimer": "No acceptance recorded for this schedule yet. Show the statement and record it now?",
        "gen_plan": "Read-only: queries the cloud and writes plan.json and reports/. No deletion is sent.\n"
                    "Stop pipelines/integrations that create resources before continuing.",
        "gen_plan_q": "Generate the plan now?", "plan_not": "Plan not generated.",
        "precheck": "\nLocal plan pre-check:",
        "list_targets": "List the {n} target(s) in the plan?",
        "no_edit": "\nDo not edit plan.json: the integrity hash rejects changes.",
        "f_age": "plan age: {age:.1f} h of {max} h allowed",
        "f_expired": "plan expired ({age:.1f} h > {max} h): generate a new plan",
        "f_created": "created_at missing or invalid",
        "f_version": "plan from version {plan}, engine {engine}: generate a new plan",
        "f_version_unk": "could not check the engine version ({err})",
        "f_subs": "plan subscription_action differs from config.json: generate a new plan",
        "f_unverified": "{n} unverified query(ies): apply is refused without --allow-incomplete-inventory",
        "f_kinds": "unverified kinds: {kinds}",
        "f_account": "plan Account ID differs from the schedule ({sched})",
        "cannot_apply": "Plan cannot be applied: {msg}",
        "banner": "PERMANENT DELETION of resources and data in the PoC account.",
        "banner2": "Targets in the plan: {n} | subscriptions: {subs} | no rollback.",
        "banner3": "Use only on an entirely disposable account. Run outside an ECS of the same account.",
        "has_unverified": "The plan has {n} unverified query(ies).",
        "partial": "Run an explicit PARTIAL teardown (--allow-incomplete-inventory)?",
        "fix_first": "Fix permissions/endpoints and generate a new plan.",
        "early": "Today ({today}) is before the scheduled date ({date}). Run the teardown early?",
        "early_no": "Teardown kept for the scheduled date.",
        "audit_ro": "Read-only: queries what is left in the account.",
        "guided_intro": "Complete flow in a single session: credentials are typed once and never stored.",
        "guided_q": "Start the guided teardown?",
        "no_report": "No reports/<run>/report.json found. Run plan, apply or audit.",
        "latest": "Latest report: {path}",
        "result": "Result: {r}",
        "no_node": "Node.js not found in PATH; this step is optional.",
        "lang_set": "Language: {lang}",
    },
}


def t(key, **kw):
    return tr(MSG, LANG, key, **kw)


class Abort(Exception):
    """Step cancelled by the user or by an unmet precondition."""


# --------------------------------------------------------------------------- util
def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_state():
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(STATE_FILE)


def ask(prompt, default=None):
    suffix = f" [{default}]" if default not in (None, "") else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value or ("" if default is None else str(default))


def confirm(prompt, default=False):
    hint = ("S/n" if default else "s/N") if LANG == "pt-BR" else ("Y/n" if default else "y/N")
    value = input(f"{prompt} ({hint}): ").strip().lower()
    if not value:
        return default
    return value in ("s", "sim", "y", "yes")


def run(cmd):
    print("\n$ " + " ".join(str(c) for c in cmd), flush=True)
    try:
        return subprocess.run([str(c) for c in cmd], cwd=ROOT, check=False).returncode
    except KeyboardInterrupt:
        return 130


def in_venv():
    return sys.prefix != getattr(sys, "base_prefix", sys.prefix)


def require_file(path, hint_key):
    if not (ROOT / path).is_file():
        raise Abort(t("missing", path=path, hint=t(hint_key)))


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def schedule_or_none():
    try:
        return poc_schedule.load()
    except Exception:
        return None


def split_emails(text):
    return [e.strip() for e in text.replace(";", ",").split(",") if e.strip()]


# ------------------------------------------------------------------------- steps
def step_integrity():
    return run([PY, "tools/check_integrity.py"])


def step_install():
    if not in_venv():
        print(t("no_venv"))
        print(t("venv_hint"))
        if not confirm(t("install_anyway")):
            raise Abort(t("install_cancel"))
    return run([PY, "-m", "pip", "install", "-r", "requirements.txt"])


def step_local_tests():
    return run([PY, "tools/check_local.py"])


def step_demo():
    return run([PY, "tools/review_report.py", "examples/report_demo.json"])


def step_config():
    modes = {"1": ("report", t("m_report")), "2": ("disable_auto_renew", t("m_renew")),
             "3": ("unsubscribe", t("m_unsub"))}
    target = ROOT / "config.json"
    if target.is_file():
        current = json.loads(target.read_text(encoding="utf-8"))
        print(t("cfg_exists", mode=current.get("subscription_action")))
        if not confirm(t("overwrite")):
            raise Abort(t("kept", file="config.json"))
    print(t("subs_title"))
    for k, (mode, desc) in modes.items():
        print(f"  {k}) {mode:<20} {desc}")
    choice = ask(t("choose"), "1")
    if choice not in modes:
        raise Abort(t("bad_option"))
    mode = modes[choice][0]
    if mode == "unsubscribe" and not confirm(t("unsub_confirm")):
        raise Abort(t("unsub_no"))
    data = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
    data["subscription_action"] = mode
    sched = schedule_or_none()
    if sched:
        data["domain_id"] = sched["customer"]["account_id"]
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.chmod(target, 0o600)
    print(t("cfg_saved", mode=mode))
    if (ROOT / "plan.json").is_file():
        print(t("plan_stale"))
    return 0


def step_schedule():
    global LANG
    current = schedule_or_none()
    base = current or poc_schedule.default_schedule()
    if current:
        print(t("status_line", **status_fields(current)))
        if not confirm(t("overwrite")):
            raise Abort(t("kept", file="schedule.json"))
    print(t("sched_intro"))
    start_default = base["poc_start_date"] or date.today().isoformat()
    s = json.loads(json.dumps(base))
    s["language"] = normalize(ask(t("q_lang"), base["language"] or LANG))
    s["timezone"] = ask(t("q_tz"), base["timezone"])
    s["customer"]["company"] = ask(t("q_company"), base["customer"]["company"])
    s["customer"]["account_id"] = ask(t("q_account"), base["customer"]["account_id"])
    s["poc_start_date"] = ask(t("q_start"), start_default)
    try:
        end_default = base["execution_date"] or (date.fromisoformat(s["poc_start_date"]) + timedelta(days=30)).isoformat()
    except ValueError:
        end_default = ""
    s["execution_date"] = ask(t("q_end"), end_default)
    try:
        s["alert_days_before"] = [int(x) for x in ask(t("q_alerts"), ",".join(
            str(a) for a in sorted(base["alert_days_before"], reverse=True))).split(",") if x.strip()]
        s["overdue_reminder_days"] = int(ask(t("q_overdue"), base["overdue_reminder_days"]))
        s["notify_time"] = ask(t("q_time"), base["notify_time"])
        for group in ("customer", "partner", "support"):
            s["recipients"][group] = split_emails(ask(t(f"q_{group}"), ", ".join(base["recipients"][group])))
        smtp = s["smtp"]
        smtp["host"] = ask(t("q_smtp_host"), base["smtp"]["host"])
        smtp["security"] = ask(t("q_smtp_sec"), base["smtp"]["security"]).lower()
        smtp["port"] = int(ask(t("q_smtp_port"), base["smtp"]["port"] if current else
                               (465 if smtp["security"] == "ssl" else 587)))
        smtp["username"] = ask(t("q_smtp_user"), base["smtp"]["username"])
        smtp["from"] = ask(t("q_smtp_from"), base["smtp"]["from"] or smtp["username"])
        saved = poc_schedule.save(s)
    except (ValueError, poc_schedule.ScheduleError) as exc:
        raise Abort(t("sched_error", msg=exc)) from None
    LANG = saved["language"]
    if saved["smtp"]["username"]:
        password = getpass.getpass(t("q_smtp_pass") + ": ")
        if password:
            print(t("pass_where"))
            if confirm(t("pass_save"), True):
                print(t("pass_saved", path=notify.save_smtp_password(password).relative_to(ROOT)))
    print(t("sched_saved", date=saved["execution_date"],
            alerts=", ".join(poc_schedule.status(saved, {}, date.today())["alert_dates"])))
    if current and current["execution_date"] != saved["execution_date"]:
        print(t("date_changed"))
    if current and poc_schedule.installed() and confirm(t("reinstall"), True):
        poc_schedule.install(saved)
    if not setup_acceptance(saved) and confirm(t("accept_now"), True):
        return step_accept()
    return 0


def setup_acceptance(schedule):
    return acceptance.latest(schedule["customer"]["account_id"], execution_date=schedule["execution_date"],
                             kind="setup")


def step_accept():
    schedule = schedule_or_none()
    sub = None
    if (ROOT / "config.json").is_file():
        sub = read_json("config.json").get("subscription_action")
    try:
        acceptance.interactive("setup", (schedule or {}).get("language") or LANG, schedule=schedule,
                               subscription_action=sub)
    except acceptance.AcceptanceError as exc:
        raise Abort(str(exc)) from None
    return 0


def step_scheduler():
    schedule = schedule_or_none()
    if not schedule:
        raise Abort(t("missing", path="schedule.json", hint=t("hint_sched")))
    print(t("cron_note"))
    print(t("installed", state=t("yes") if poc_schedule.installed() else t("no")))
    print(t("sched_menu"))
    choice = ask(t("choose"), "1")
    try:
        if choice == "1":
            return poc_schedule.install(schedule)
        if choice == "2":
            return poc_schedule.uninstall(schedule)
        if choice == "3":
            print(json.dumps({"sent_to": poc_schedule.send_test(schedule)}, ensure_ascii=False))
            return 0
        if choice == "4":
            state = poc_schedule.load_state()
            today = poc_schedule.today_for(schedule)
            event = poc_schedule.pending_event(schedule, state, today)
            if not event:
                # Show what the next alert will look like.
                first = min(poc_schedule.status(schedule, state, today)["alert_dates"])
                today = max(today, date.fromisoformat(first))
            return poc_schedule.tick(schedule, today=today, dry_run=True)
    except notify.NotifyError as exc:
        raise Abort(str(exc)) from None
    raise Abort(t("bad_option"))


def status_fields(schedule):
    state = poc_schedule.load_state()
    st = poc_schedule.status(schedule, state, poc_schedule.today_for(schedule))
    try:
        inst = t("yes") if poc_schedule.installed() else t("no")
    except Exception:
        inst = "?"
    return {"company": schedule["customer"]["company"], "account": schedule["customer"]["account_id"],
            "date": schedule["execution_date"], "phase": t(f"phase_{st['phase']}"), "days": st["days_remaining"],
            "inst": inst}


def step_status():
    schedule = schedule_or_none()
    if not schedule:
        raise Abort(t("no_sched"))
    print(t("status_line", **status_fields(schedule)))
    rec = setup_acceptance(schedule)
    print(t("acc_ok", when=rec["accepted_at_utc"], name=rec["name"]) if rec else t("acc_missing"))
    state = poc_schedule.load_state()
    event = poc_schedule.pending_event(schedule, state, poc_schedule.today_for(schedule))
    code = 0
    if event:
        if confirm(t("pending", kind=event[0]), True):
            code = poc_schedule.tick(schedule)
    else:
        print(t("nothing_pending"))
    if not poc_schedule.is_completed(schedule, state) and \
            poc_schedule.status(schedule, state, poc_schedule.today_for(schedule))["phase"] in ("due", "overdue") and \
            confirm(t("mark_done")):
        poc_schedule.mark_completed(schedule, "marked via menu")
        print(t("marked"))
    return code


def step_plan():
    require_file("config.json", "hint_cfg")
    print(t("gen_plan"))
    if not confirm(t("gen_plan_q"), True):
        raise Abort(t("plan_not"))
    return run([PY, "tools/cloud_session.py", "plan", "--config", "config.json", "--plan", "plan.json",
                "--lang", LANG])


def plan_findings(plan, cfg, schedule=None):
    """Local pre-checks equivalent to those cleanup.py performs on apply."""
    issues, warnings = [], []
    try:
        created = datetime.fromisoformat(plan["created_at"])
        age_h = (datetime.now(timezone.utc) - created).total_seconds() / 3600
        max_h = cfg.get("plan_max_age_hours", 24)
        if age_h > max_h:
            issues.append(t("f_expired", age=age_h, max=max_h))
        else:
            warnings.append(t("f_age", age=age_h, max=max_h))
    except (KeyError, ValueError):
        issues.append(t("f_created"))
    try:
        sys.path.insert(0, str(ROOT))
        import cleanup  # noqa: E402  (version check only; no cloud access)
        if plan.get("version") != cleanup.VERSION:
            issues.append(t("f_version", plan=plan.get("version"), engine=cleanup.VERSION))
    except Exception as exc:  # pragma: no cover - environment dependent
        warnings.append(t("f_version_unk", err=type(exc).__name__))
    if plan.get("subscription_action") != cfg.get("subscription_action"):
        issues.append(t("f_subs"))
    if schedule and plan.get("domain_id") != schedule["customer"]["account_id"]:
        issues.append(t("f_account", sched=schedule["customer"]["account_id"]))
    errors = plan.get("errors", [])
    if errors:
        issues.append(t("f_unverified", n=len(errors)))
        kinds = sorted({e.get("kind", "?") for e in errors})
        warnings.append(t("f_kinds", kinds=", ".join(kinds[:15]) + (" ..." if len(kinds) > 15 else "")))
    return issues, warnings


def step_review_plan():
    require_file("plan.json", "hint_plan")
    code = run([PY, "tools/review_report.py", "plan.json"])
    if code != 0:
        return code
    plan = read_json("plan.json")
    cfg = read_json("config.json") if (ROOT / "config.json").is_file() else {}
    issues, warnings = plan_findings(plan, cfg, schedule_or_none())
    print(t("precheck"))
    for w in warnings:
        print("  - " + w)
    for i in issues:
        print("  ! " + i)
    resources = plan.get("resources", [])
    if resources and confirm(t("list_targets", n=len(resources)), True):
        for r in sorted(resources, key=lambda r: (r["scope"].get("region", ""), r["kind"], r["id"])):
            print(f"  {r['scope'].get('region', ''):<18} {r['kind']:<28} {r.get('action', ''):<16} "
                  f"{r.get('name', '')} ({r['id']})")
    print(t("no_edit"))
    return 2 if issues else 0


def step_apply():
    require_file("config.json", "hint_cfg")
    require_file("plan.json", "hint_plan")
    plan = read_json("plan.json")
    cfg = read_json("config.json")
    schedule = schedule_or_none()
    issues, _ = plan_findings(plan, cfg, schedule)
    unverified = t("f_unverified", n=len(plan.get("errors", [])))
    blocking = [i for i in issues if i != unverified]
    if blocking:
        raise Abort(t("cannot_apply", msg="; ".join(blocking)))
    print("=" * 78)
    print(t("banner"))
    print(t("banner2", n=len(plan.get("resources", [])), subs=cfg.get("subscription_action")))
    print(t("banner3"))
    print("=" * 78)
    allow_incomplete = False
    if plan.get("errors"):
        print(t("has_unverified", n=len(plan["errors"])))
        allow_incomplete = confirm(t("partial"))
        if not allow_incomplete:
            raise Abort(t("fix_first"))
    if schedule:
        today = poc_schedule.today_for(schedule)
        if today.isoformat() < schedule["execution_date"] and not confirm(
                t("early", today=today, date=schedule["execution_date"])):
            raise Abort(t("early_no"))
    try:
        record, _ = acceptance.interactive("execution", (schedule or {}).get("language") or LANG,
                                           schedule=schedule, plan=plan)
    except acceptance.AcceptanceError as exc:
        raise Abort(str(exc)) from None
    cmd = [PY, "tools/cloud_session.py", "apply", "--config", "config.json", "--plan", "plan.json",
           "--confirm-domain", record["account_id"], "--acknowledge-data-loss", "--lang", LANG]
    if allow_incomplete:
        cmd.append("--allow-incomplete-inventory")
    return run(cmd)


def step_guided():
    require_file("config.json", "hint_cfg")
    print(t("guided_intro"))
    if not confirm(t("guided_q")):
        raise Abort(t("plan_not"))
    return run([PY, "tools/cloud_session.py", "guided", "--config", "config.json", "--plan", "plan.json",
                "--lang", LANG])


def step_audit():
    require_file("config.json", "hint_cfg")
    print(t("audit_ro"))
    return run([PY, "tools/cloud_session.py", "audit", "--config", "config.json", "--lang", LANG])


def latest_report():
    reports = [p for p in (ROOT / "reports").glob("*/report.json") if not p.parent.name.startswith("offline_")]
    return max(reports, key=lambda p: p.parent.name) if reports else None


def step_last_report():
    report = latest_report()
    if not report:
        raise Abort(t("no_report"))
    print(t("latest", path=report.relative_to(ROOT)))
    code = run([PY, "tools/review_report.py", str(report.relative_to(ROOT))])
    data = json.loads(report.read_text(encoding="utf-8"))
    print(t("result", r=data.get("result")))
    for f in data.get("execution_failures", [])[:20]:
        print(f"  ! {f.get('kind')} {f.get('id', '')} {f.get('reason', f.get('exception', ''))}")
    return code


def step_postman_guard():
    node = shutil.which("node")
    if not node:
        raise Abort(t("no_node"))
    return run([node, "postman/test_guard.cjs"])


# (number, cloud access, destructive, interactive-only, function)
STEPS = [
    (1, False, False, False, step_integrity),
    (2, False, False, False, step_install),
    (3, False, False, False, step_local_tests),
    (4, False, False, False, step_demo),
    (5, False, False, True, step_config),
    (6, False, False, True, step_schedule),
    (7, False, False, True, step_accept),
    (8, False, False, True, step_scheduler),
    (9, False, False, True, step_status),
    (10, True, False, True, step_plan),
    (11, False, False, True, step_review_plan),
    (12, True, True, True, step_apply),
    (13, True, True, True, step_guided),
    (14, True, False, True, step_audit),
    (15, False, False, False, step_last_report),
    (16, False, False, False, step_postman_guard),
]
BY_NUM = {s[0]: s for s in STEPS}


def parse_selection(text):
    """'1,3-5' -> [1, 3, 4, 5]; keeps the given order and removes repetitions."""
    result = []
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            nums = range(int(a), int(b) + 1)
        else:
            nums = [int(part)]
        for n in nums:
            if n not in BY_NUM:
                raise ValueError(f"step {n}")
            if n not in result:
                result.append(n)
    if not result:
        raise ValueError("empty")
    return result


def render_menu(state):
    lines = ["", t("title"), "-" * 78]
    schedule = schedule_or_none()
    if schedule:
        try:
            lines.append(t("status_line", **status_fields(schedule)))
            lines.append("-" * 78)
        except Exception:
            pass
    accepted = bool(schedule and setup_acceptance(schedule))
    for num, cloud, destructive, _, _ in STEPS:
        st = state.get(str(num), {})
        if num == 7 and accepted:
            st = {"status": "ok"}  # acceptance may also be recorded from step 6
        mark = {"ok": "[✓]", "falhou": "[✗]", "failed": "[✗]", "cancelado": "[-]",
                "cancelled": "[-]"}.get(st.get("status"), "[ ]")
        tags = ("  ☁" if cloud else "") + (t("destructive") if destructive else "")
        lines.append(f"{mark} {num:>2}. {t(f's{num}')}{tags}")
    lines += ["-" * 78, t("legend"), t("prompt")]
    return "\n".join(lines)


def execute(num, state, interactive=True):
    _, cloud, _, interactive_only, func = BY_NUM[num]
    print("\n" + "=" * 78 + "\n" + t("step", n=num, title=t(f"s{num}")) + "\n" + "=" * 78)
    if interactive_only and not interactive:
        print(t("only_interactive"))
        code, status = 2, "cancelled"
    else:
        try:
            code = func()
            status = "ok" if code == 0 else "failed"
        except Abort as exc:
            print(t("cancelled", msg=exc))
            code, status = None, "cancelled"
        except (KeyboardInterrupt, EOFError):
            print("\n" + t("interrupted"))
            code, status = 130, "cancelled"
    if code is not None:
        meaning = (t(f"exit{code}") if cloud and code in (0, 1, 2, 130)
                   else {0: t("ok"), 130: t("exit130")}.get(code, t("fail")))
        print("\n" + t("exit", code=code, meaning=meaning))
    state[str(num)] = {"status": status, "exit_code": code, "time": now()}
    save_state(state)
    return status == "ok"


def startup():
    """Disclaimer notice, acceptance prompt and catch-up of pending e-mail notices."""
    print("\n" + "!" * 78 + "\n" + t("disclaimer_notice") + "\n" + "!" * 78)
    schedule = schedule_or_none()
    if not schedule:
        return
    try:
        if not setup_acceptance(schedule) and confirm(t("show_disclaimer"), True):
            execute(7, load_state())
        state = poc_schedule.load_state()
        event = poc_schedule.pending_event(schedule, state, poc_schedule.today_for(schedule))
        if event and confirm(t("pending", kind=event[0]), True):
            poc_schedule.tick(schedule)
    except (KeyboardInterrupt, EOFError):
        print()


def interactive():
    global LANG
    if not in_venv():
        print(t("no_venv"))
    startup()
    while True:
        state = load_state()
        print(render_menu(state))
        try:
            choice = input("> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if choice in ("q", "0", "sair", "quit"):
            return 0
        if choice == "l":
            save_state({"language": state.get("language", LANG)})
            continue
        if choice == "i":
            LANG = "en" if LANG == "pt-BR" else "pt-BR"
            state["language"] = LANG
            save_state(state)
            print(t("lang_set", lang=LANG))
            continue
        try:
            selection = parse_selection(choice)
        except ValueError as exc:
            print(t("invalid", msg=exc))
            continue
        for i, num in enumerate(selection):
            ok = execute(num, state)
            if not ok and i + 1 < len(selection):
                print(t("seq_stop"))
                break
            if i + 1 < len(selection):
                input(t("next"))
        input(t("back"))


def main(argv=None):
    global LANG
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="list steps and recorded status")
    parser.add_argument("--run", metavar="STEPS", help="run non-interactive steps, e.g. 1,3-4")
    parser.add_argument("--lang", help="pt-BR or en")
    args = parser.parse_args(argv)
    state = load_state()
    LANG = normalize(args.lang or os.environ.get("POC_LANG") or state.get("language")
                     or (schedule_or_none() or {}).get("language"))
    if args.list:
        print(render_menu(state))
        return 0
    if args.run:
        try:
            selection = parse_selection(args.run)
        except ValueError as exc:
            parser.error(str(exc))
        for num in selection:
            if not execute(num, state, interactive=False):
                return 2
        return 0
    return interactive()


if __name__ == "__main__":
    sys.exit(main())
