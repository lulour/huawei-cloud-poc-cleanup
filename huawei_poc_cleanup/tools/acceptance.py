#!/usr/bin/env python3
"""Disclaimer acceptance: display, record (JSON + Markdown) and e-mail delivery.

Kinds:
  setup     - accepted when the PoC end date is scheduled;
  execution - accepted right before apply, bound to the exact plan.json hash.

Records are written to acceptances/ and carry record_sha256 (detects accidental
edits; it is NOT a cryptographic signature of authorship) and the SHA-256 of
the disclaimer text that was displayed.

Commands: accept [--kind setup|execution] [--plan plan.json] [--lang pt-BR|en]
          list | verify FILE | send FILE
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import getpass
import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notify  # noqa: E402
import poc_schedule  # noqa: E402
from i18n import normalize, tr  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ACCEPT_DIR = ROOT / "acceptances"
DELIVERY_LOG = ROOT / "reports" / "acceptance_delivery.jsonl"
DISCLAIMERS = {"pt-BR": ROOT / "docs" / "DISCLAIMER.pt-BR.md", "en": ROOT / "docs" / "DISCLAIMER.en.md"}
PHRASE = {"pt-BR": "EU ACEITO", "en": "I ACCEPT"}
KINDS = ("setup", "execution")
SCHEMA = "huawei-poc-cleanup/acceptance/v1"


class AcceptanceError(Exception):
    pass


MSG = {
    "pt-BR": {
        "title_setup": "Aceite do agendamento do encerramento",
        "title_execution": "Aceite de EXECUÇÃO do encerramento (exclusão permanente)",
        "context": "Contexto deste aceite",
        "company": "Empresa", "account": "Account ID", "start": "Início da PoC", "date": "Data programada",
        "alerts": "Avisos (dias antes)", "subs": "Assinaturas (subscription_action)",
        "plan": "Plano (integrity_hash)", "targets": "Alvos no plano", "not_scheduled": "sem agendamento",
        "ask_name": "Nome completo", "ask_email": "E-mail", "ask_role": "Cargo/função",
        "ask_company": "Empresa", "ask_account": "Account ID da conta PoC",
        "ask_phrase": 'Para aceitar, digite exatamente "{phrase}"',
        "err_empty": "{field} é obrigatório.", "err_email": "E-mail inválido.",
        "err_account": "Account ID diferente do {source} ({expected}).",
        "err_phrase": "Frase de aceite não confere; nada foi registrado.",
        "saved": "Aceite registrado:\n  {json}\n  {md}",
        "sent": "Comprovante enviado por e-mail para: {to}",
        "send_failed": "O e-mail não foi enviado ({error}). Envie os arquivos acima manualmente ao parceiro/atendimento.",
        "no_smtp": "Sem agendamento/SMTP configurado: envie os arquivos acima manualmente ao parceiro/atendimento.",
        "subject": "[PoC Huawei Cloud] Aceite de {kind} registrado - {company} - conta {account}",
        "body": "Foi registrado um aceite do termo de encerramento da PoC Huawei Cloud.\n\n"
                "Tipo: {kind}\nNome: {name} <{email}>\nCargo: {role}\nEmpresa: {company}\n"
                "Account ID: {account}\nData programada: {date}\nRegistrado em (UTC): {when}\n"
                "Hash do termo exibido: {dhash}\nHash do registro: {rhash}\n\n"
                "Os arquivos JSON e Markdown do aceite estão anexados. O hash detecta alterações acidentais; "
                "não é assinatura digital.\n",
        "kind_setup": "agendamento", "kind_execution": "execução",
        "md_title": "Comprovante de aceite", "md_fields": "Dados do aceite", "md_text": "Texto aceito",
    },
    "en": {
        "title_setup": "Teardown schedule acceptance",
        "title_execution": "Teardown EXECUTION acceptance (permanent deletion)",
        "context": "Context of this acceptance",
        "company": "Company", "account": "Account ID", "start": "PoC start", "date": "Scheduled date",
        "alerts": "Alerts (days before)", "subs": "Subscriptions (subscription_action)",
        "plan": "Plan (integrity_hash)", "targets": "Targets in the plan", "not_scheduled": "not scheduled",
        "ask_name": "Full name", "ask_email": "E-mail", "ask_role": "Role/title",
        "ask_company": "Company", "ask_account": "Account ID of the PoC account",
        "ask_phrase": 'To accept, type exactly "{phrase}"',
        "err_empty": "{field} is required.", "err_email": "Invalid e-mail.",
        "err_account": "Account ID differs from the {source} ({expected}).",
        "err_phrase": "Acceptance phrase does not match; nothing was recorded.",
        "saved": "Acceptance recorded:\n  {json}\n  {md}",
        "sent": "Receipt e-mailed to: {to}",
        "send_failed": "The e-mail was not sent ({error}). Send the files above manually to the partner/support.",
        "no_smtp": "No schedule/SMTP configured: send the files above manually to the partner/support.",
        "subject": "[Huawei Cloud PoC] {kind} acceptance recorded - {company} - account {account}",
        "body": "An acceptance of the Huawei Cloud PoC teardown statement was recorded.\n\n"
                "Kind: {kind}\nName: {name} <{email}>\nRole: {role}\nCompany: {company}\n"
                "Account ID: {account}\nScheduled date: {date}\nRecorded at (UTC): {when}\n"
                "Hash of the displayed statement: {dhash}\nRecord hash: {rhash}\n\n"
                "The acceptance JSON and Markdown files are attached. The hash detects accidental changes; "
                "it is not a digital signature.\n",
        "kind_setup": "schedule", "kind_execution": "execution",
        "md_title": "Acceptance receipt", "md_fields": "Acceptance data", "md_text": "Accepted text",
    },
}


def disclaimer(lang):
    path = DISCLAIMERS[normalize(lang)]
    text = path.read_text(encoding="utf-8")
    return text, hashlib.sha256(text.encode("utf-8")).hexdigest(), path


def record_hash(record):
    body = {k: v for k, v in record.items() if k != "record_sha256"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def kit_version():
    return poc_schedule.KIT_VERSION


def load_optional_schedule():
    try:
        return poc_schedule.load()
    except Exception:
        return None


def load_plan(path):
    plan = json.loads(Path(path).read_text(encoding="utf-8"))
    if not plan.get("integrity_hash") or not plan.get("domain_id"):
        raise AcceptanceError("plan.json without integrity_hash/domain_id")
    return plan


def build(kind, lang, answers, schedule=None, plan=None, subscription_action=None, now=None):
    """Pure constructor of an acceptance record (validated)."""
    if kind not in KINDS:
        raise AcceptanceError(f"kind must be one of {KINDS}")
    lang = normalize(lang)
    _, dhash, dpath = disclaimer(lang)
    if answers.get("phrase") != PHRASE[lang]:
        raise AcceptanceError(tr(MSG, lang, "err_phrase"))
    for field in ("name", "email", "role", "company", "account_id"):
        if not str(answers.get(field, "")).strip():
            raise AcceptanceError(tr(MSG, lang, "err_empty", field=field))
    if not notify.valid_email(answers["email"]):
        raise AcceptanceError(tr(MSG, lang, "err_email"))
    if schedule and answers["account_id"] != schedule["customer"]["account_id"]:
        raise AcceptanceError(tr(MSG, lang, "err_account", source="schedule.json",
                                 expected=schedule["customer"]["account_id"]))
    if kind == "execution":
        if not plan:
            raise AcceptanceError("execution acceptance requires plan.json")
        if answers["account_id"] != plan["domain_id"]:
            raise AcceptanceError(tr(MSG, lang, "err_account", source="plan.json", expected=plan["domain_id"]))
    record = {
        "schema": SCHEMA,
        "kit_version": kit_version(),
        "kind": kind,
        "accepted_at_utc": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
        "language": lang,
        "name": answers["name"].strip(),
        "email": answers["email"].strip(),
        "role": answers["role"].strip(),
        "company": answers["company"].strip(),
        "account_id": answers["account_id"].strip(),
        "poc_start_date": schedule["poc_start_date"] if schedule else None,
        "execution_date": schedule["execution_date"] if schedule else None,
        "alert_days_before": schedule["alert_days_before"] if schedule else None,
        "timezone": schedule["timezone"] if schedule else None,
        "subscription_action": (plan or {}).get("subscription_action") or subscription_action,
        "plan_integrity_hash": plan["integrity_hash"] if plan else None,
        "plan_created_at": plan.get("created_at") if plan else None,
        "plan_resource_count": len(plan.get("resources", [])) if plan else None,
        "plan_unverified_queries": len(plan.get("errors", [])) if plan else None,
        "disclaimer_file": dpath.relative_to(ROOT).as_posix(),
        "disclaimer_sha256": dhash,
        "typed_phrase": answers["phrase"],
        "host": socket.gethostname(),
        "os_user": _os_user(),
        "os": platform.platform(terse=True),
    }
    record["record_sha256"] = record_hash(record)
    return record


def _os_user():
    try:
        return getpass.getuser()
    except Exception:
        return None


def render_md(record):
    lang = record["language"]
    text, _, _ = disclaimer(lang)
    rows = "\n".join(f"| {k} | {'' if v is None else v} |" for k, v in record.items())
    return (f"# {tr(MSG, lang, 'md_title')}\n\n## {tr(MSG, lang, 'md_fields')}\n\n| campo / field | valor / value |\n"
            f"| --- | --- |\n{rows}\n\n## {tr(MSG, lang, 'md_text')}\n\n{text}")


def save(record, directory=None):
    directory = Path(directory or ACCEPT_DIR)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = record["accepted_at_utc"].replace(":", "").replace("-", "").replace("+0000", "Z")
    name = f"aceite_{record['kind']}_{record['account_id']}_{stamp}"
    n = 1
    while (directory / f"{name}.json").exists() or (directory / f"{name}.md").exists():
        n += 1
        name = f"aceite_{record['kind']}_{record['account_id']}_{stamp}_{n}"
    jpath, mpath = directory / f"{name}.json", directory / f"{name}.md"
    for path, content in ((jpath, json.dumps(record, indent=2, ensure_ascii=False) + "\n"), (mpath, render_md(record))):
        with open(path, "x", encoding="utf-8") as f:
            os.chmod(path, 0o600)
            f.write(content)
    return jpath, mpath


def verify(record):
    """True when the record is unmodified and its disclaimer text is unchanged."""
    try:
        if record.get("schema") != SCHEMA or record.get("record_sha256") != record_hash(record):
            return False
        return disclaimer(record["language"])[1] == record["disclaimer_sha256"]
    except Exception:
        return False


def all_records(directory=None):
    directory = Path(directory or ACCEPT_DIR)
    result = []
    for path in sorted(directory.glob("aceite_*.json")):
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if verify(rec):
            result.append((path, rec))
    return result


def latest(account_id, execution_date=None, kind=None, plan_hash=None, max_age_hours=None, directory=None):
    now = datetime.now(timezone.utc)
    found = None
    for _, rec in all_records(directory):
        if rec["account_id"] != account_id or (kind and rec["kind"] != kind):
            continue
        # A setup acceptance is valid only for the date it agreed to; changing the
        # date requires a new acceptance.
        if execution_date and rec["kind"] == "setup" and rec.get("execution_date") != execution_date:
            continue
        if plan_hash and rec.get("plan_integrity_hash") != plan_hash:
            continue
        when = datetime.fromisoformat(rec["accepted_at_utc"])
        if max_age_hours is not None and (now - when).total_seconds() > max_age_hours * 3600:
            continue
        if not found or rec["accepted_at_utc"] > found["accepted_at_utc"]:
            found = rec
    return found


def require_execution(account_id, plan_path, max_age_hours=24, directory=None):
    """Used by cloud_session.py before apply: acceptance bound to this exact plan."""
    plan = load_plan(plan_path)
    rec = latest(account_id, kind="execution", plan_hash=plan["integrity_hash"],
                 max_age_hours=max_age_hours, directory=directory)
    if not rec:
        raise AcceptanceError("No valid execution acceptance for this account and plan.json (last 24 h). "
                              "Run menu.py step 12/13 or: python tools/acceptance.py accept --kind execution")
    return rec


def deliver(record, paths, schedule, sender=None):
    """E-mail the receipt to partner/support (cc customer + acceptor). Returns recipients."""
    lang = record["language"]
    rec = schedule["recipients"]
    to = list(dict.fromkeys(rec.get("partner", []) + rec.get("support", [])))
    cc = [e for e in dict.fromkeys(rec.get("customer", []) + [record["email"]]) if e not in to]
    kind = tr(MSG, lang, f"kind_{record['kind']}")
    subject = tr(MSG, lang, "subject", kind=kind, company=record["company"], account=record["account_id"])
    body = tr(MSG, lang, "body", kind=kind, name=record["name"], email=record["email"], role=record["role"],
              company=record["company"], account=record["account_id"], date=record.get("execution_date") or "-",
              when=record["accepted_at_utc"], dhash=record["disclaimer_sha256"], rhash=record["record_sha256"])
    sent = (sender or notify.send)(schedule["smtp"], to, subject, body, cc=cc, attachments=paths)
    _log_delivery(record, "sent", recipients=sent)
    return sent


def _log_delivery(record, status, **fields):
    DELIVERY_LOG.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    entry = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": status,
             "record_sha256": record["record_sha256"], "kind": record["kind"], **fields}
    with open(DELIVERY_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def context_lines(kind, lang, schedule, plan, subscription_action):
    na = tr(MSG, lang, "not_scheduled")
    lines = [f"{tr(MSG, lang, 'context')}:"]
    if schedule:
        lines += [f"  {tr(MSG, lang, 'company')}: {schedule['customer']['company']}",
                  f"  {tr(MSG, lang, 'account')}: {schedule['customer']['account_id']}",
                  f"  {tr(MSG, lang, 'start')}: {schedule['poc_start_date']}",
                  f"  {tr(MSG, lang, 'date')}: {schedule['execution_date']} ({schedule['timezone']})",
                  f"  {tr(MSG, lang, 'alerts')}: {schedule['alert_days_before']}"]
    else:
        lines.append(f"  {tr(MSG, lang, 'date')}: {na}")
    lines.append(f"  {tr(MSG, lang, 'subs')}: {(plan or {}).get('subscription_action') or subscription_action or '-'}")
    if plan:
        lines += [f"  {tr(MSG, lang, 'account')} (plan): {plan['domain_id']}",
                  f"  {tr(MSG, lang, 'plan')}: {plan['integrity_hash'][:16]}...",
                  f"  {tr(MSG, lang, 'targets')}: {len(plan.get('resources', []))}"]
    return lines


def shown(path):
    path = Path(path)
    try:
        return path.relative_to(ROOT)
    except ValueError:
        return path


def interactive(kind, lang, schedule=None, plan=None, subscription_action=None, input_fn=None, out=print,
                sender=None):
    """Show the disclaimer, collect answers, save and deliver. Returns (record, paths)."""
    input_fn = input_fn or input  # resolved at call time (testable, honours patched input)
    sender = sender or notify.send
    lang = normalize(lang)
    text, _, _ = disclaimer(lang)
    out("=" * 78)
    out(tr(MSG, lang, f"title_{kind}").upper())
    out("=" * 78)
    out(text)
    out("\n".join(context_lines(kind, lang, schedule, plan, subscription_action)))
    out("-" * 78)
    default_company = schedule["customer"]["company"] if schedule else ""
    default_account = schedule["customer"]["account_id"] if schedule else (plan or {}).get("domain_id", "")

    def ask(key, default=""):
        hint = f" [{default}]" if default else ""
        return input_fn(f"{tr(MSG, lang, key)}{hint}: ").strip() or default

    answers = {"name": ask("ask_name"), "email": ask("ask_email"), "role": ask("ask_role"),
               "company": ask("ask_company", default_company), "account_id": ask("ask_account", default_account)}
    answers["phrase"] = input_fn(tr(MSG, lang, "ask_phrase", phrase=PHRASE[lang]) + ": ").strip()
    record = build(kind, lang, answers, schedule=schedule, plan=plan, subscription_action=subscription_action)
    paths = save(record)
    out(tr(MSG, lang, "saved", json=shown(paths[0]), md=shown(paths[1])))
    if schedule and notify.smtp_configured(schedule.get("smtp")):
        try:
            out(tr(MSG, lang, "sent", to=", ".join(deliver(record, paths, schedule, sender=sender))))
        except notify.NotifyError as exc:
            _log_delivery(record, "failed", error=str(exc))
            out(tr(MSG, lang, "send_failed", error=exc))
    else:
        _log_delivery(record, "manual")
        out(tr(MSG, lang, "no_smtp"))
    return record, paths


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["accept", "list", "verify", "send"])
    p.add_argument("file", nargs="?")
    p.add_argument("--kind", choices=KINDS, default="setup")
    p.add_argument("--plan", default="plan.json")
    p.add_argument("--config", default="config.json")
    p.add_argument("--lang")
    args = p.parse_args(argv)
    schedule = load_optional_schedule()
    lang = normalize(args.lang or (schedule or {}).get("language") or os.environ.get("POC_LANG"))
    try:
        if args.command == "accept":
            plan = load_plan(args.plan) if args.kind == "execution" else None
            sub = None
            if Path(args.config).is_file():
                sub = json.loads(Path(args.config).read_text(encoding="utf-8")).get("subscription_action")
            interactive(args.kind, lang, schedule=schedule, plan=plan, subscription_action=sub)
            return 0
        if args.command == "list":
            for path, rec in all_records():
                print(f"{rec['accepted_at_utc']}  {rec['kind']:<9}  {rec['account_id']}  {rec['name']} <{rec['email']}>"
                      f"  {shown(path)}")
            return 0
        if not args.file:
            p.error("FILE is required")
        rec = json.loads(Path(args.file).read_text(encoding="utf-8"))
        if args.command == "verify":
            ok = verify(rec)
            print(json.dumps({"valid": ok, "record_sha256": rec.get("record_sha256")}))
            return 0 if ok else 2
        if not verify(rec):
            raise AcceptanceError("record is invalid or was modified")
        if not schedule:
            raise AcceptanceError("schedule.json with SMTP is required to send")
        md = Path(args.file).with_suffix(".md")
        print(json.dumps({"sent_to": deliver(rec, [Path(args.file)] + ([md] if md.is_file() else []), schedule)}))
        return 0
    except (AcceptanceError, notify.NotifyError, poc_schedule.ScheduleError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print(file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
