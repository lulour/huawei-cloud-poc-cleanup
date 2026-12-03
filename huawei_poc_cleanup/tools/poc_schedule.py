#!/usr/bin/env python3
"""PoC end-date scheduling and e-mail alerts. Never uses cloud credentials.

The daily operating-system scheduler (cron or Windows Task Scheduler) runs
`poc_schedule.py tick`. Each tick sends at most one pending notice:
  * alert   - N days before execution_date (alert_days_before, e.g. [3]);
  * due     - on execution_date;
  * overdue - every overdue_reminder_days after the date, until marked complete.
The teardown itself is NOT executed here: a person runs the guided flow in
menu.py on the scheduled date (AK/SK are typed, never stored).

Commands: status | tick [--dry-run] [--today YYYY-MM-DD] | test-email |
          install [--dry-run] | uninstall [--dry-run] | complete
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notify  # noqa: E402
from i18n import LANGS, normalize, tr  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCHEDULE_FILE = ROOT / "schedule.json"
STATE_FILE = ROOT / "reports" / "schedule_state.json"
EVENTS_FILE = ROOT / "reports" / "schedule_events.jsonl"
KIT_VERSION = "1.1.0"
ACCOUNT_RE = re.compile(r"[A-Za-z0-9-]{16,64}")


class ScheduleError(Exception):
    pass


def default_schedule():
    return {
        "language": "pt-BR",
        "timezone": "America/Sao_Paulo",
        "customer": {"company": "", "account_id": ""},
        "poc_start_date": "",
        "execution_date": "",
        "alert_days_before": [3],
        "overdue_reminder_days": 1,
        "notify_time": "09:00",
        "recipients": {"customer": [], "partner": [], "support": []},
        "smtp": {"host": "", "port": 587, "security": "starttls", "username": "", "from": ""},
    }


def parse_date(value, field):
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ScheduleError(f"{field}: use YYYY-MM-DD") from None


def zone(name):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        raise ScheduleError(f"timezone '{name}' not found (on Windows install requirements.txt: tzdata)") from None


def validate(data):
    """Return a normalized copy of the schedule or raise ScheduleError."""
    base = default_schedule()
    unknown = set(data) - set(base)
    if unknown:
        raise ScheduleError(f"unknown keys: {sorted(unknown)}")
    s = json.loads(json.dumps({**base, **data}))
    s["language"] = normalize(s["language"])
    zone(s["timezone"])
    start = parse_date(s["poc_start_date"], "poc_start_date")
    end = parse_date(s["execution_date"], "execution_date")
    if end <= start:
        raise ScheduleError("execution_date must be after poc_start_date")
    alerts = s["alert_days_before"]
    if (not isinstance(alerts, list) or not alerts or len(set(alerts)) != len(alerts)
            or not all(isinstance(a, int) and 1 <= a <= 365 for a in alerts)):
        raise ScheduleError("alert_days_before: non-empty list of distinct integers 1..365")
    if max(alerts) > (end - start).days:
        raise ScheduleError("alert_days_before cannot be earlier than poc_start_date")
    if not isinstance(s["overdue_reminder_days"], int) or not 0 <= s["overdue_reminder_days"] <= 30:
        raise ScheduleError("overdue_reminder_days: integer 0..30 (0 disables)")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(s["notify_time"])):
        raise ScheduleError("notify_time: HH:MM (24h)")
    cust = s["customer"]
    if set(cust) - {"company", "account_id"}:
        raise ScheduleError("customer: only company and account_id")
    if not str(cust.get("company", "")).strip():
        raise ScheduleError("customer.company is required")
    if not ACCOUNT_RE.fullmatch(str(cust.get("account_id", ""))):
        raise ScheduleError("customer.account_id must be the Account ID (domain ID), not a Project ID")
    rec = s["recipients"]
    if set(rec) - {"customer", "partner", "support"}:
        raise ScheduleError("recipients: only customer, partner and support")
    for group in ("customer", "partner", "support"):
        rec.setdefault(group, [])
        bad = [e for e in rec[group] if not notify.valid_email(e)]
        if bad:
            raise ScheduleError(f"recipients.{group}: invalid e-mail(s) {bad}")
    if not rec["customer"]:
        raise ScheduleError("recipients.customer needs at least one e-mail")
    if not (rec["partner"] or rec["support"]):
        raise ScheduleError("recipients.partner or recipients.support needs at least one e-mail")
    smtp = s["smtp"]
    if set(smtp) - set(base["smtp"]):
        raise ScheduleError("smtp: only host, port, security, username, from")
    if not re.fullmatch(r"[A-Za-z0-9.-]+", str(smtp.get("host", ""))):
        raise ScheduleError("smtp.host is required (e.g. smtp.office365.com)")
    if smtp.get("security") not in ("starttls", "ssl"):
        raise ScheduleError("smtp.security: starttls or ssl")
    if not isinstance(smtp.get("port"), int) or not 1 <= smtp["port"] <= 65535:
        raise ScheduleError("smtp.port: 1..65535")
    if not notify.valid_email(smtp.get("from", "")):
        raise ScheduleError("smtp.from must be an e-mail address")
    return s


def load(path=None):
    path = Path(path or SCHEDULE_FILE)
    if not path.is_file():
        raise ScheduleError(f"{path.name} not found: configure it in menu.py (step 6)")
    return validate(json.loads(path.read_text(encoding="utf-8")))


def save(schedule, path=None):
    s = validate(schedule)
    path = Path(path or SCHEDULE_FILE)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    return s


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


def log_event(event_name, **fields):
    EVENTS_FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    entry = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "event": event_name, **fields}
    with open(EVENTS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def today_for(schedule):
    return datetime.now(zone(schedule["timezone"])).date()


def is_completed(schedule, state):
    return schedule["execution_date"] in state.get("completed", {})


def status(schedule, state, today):
    end = date.fromisoformat(schedule["execution_date"])
    days = (end - today).days
    first_alert = max(schedule["alert_days_before"])
    if is_completed(schedule, state):
        phase = "completed"
    elif days > first_alert:
        phase = "scheduled"
    elif days > 0:
        phase = "alert"
    elif days == 0:
        phase = "due"
    else:
        phase = "overdue"
    alert_dates = sorted(date.fromordinal(end.toordinal() - d).isoformat() for d in schedule["alert_days_before"])
    return {"phase": phase, "days_remaining": days, "execution_date": end.isoformat(),
            "alert_dates": alert_dates, "today": today.isoformat()}


def pending_event(schedule, state, today):
    """Return (kind, key, days) for the single notice due now, or None.

    Catch-up rule: if the machine was off, only the most relevant notice is sent
    (e.g. after the date only 'due'/'overdue', never stale pre-alerts)."""
    if is_completed(schedule, state):
        return None
    end = date.fromisoformat(schedule["execution_date"])
    days = (end - today).days
    sent = state.get("sent", {})
    if days > 0:
        covering = [d for d in schedule["alert_days_before"] if days <= d]
        if not covering:
            return None
        key = f"{end}:alert-{min(covering)}"
        return None if key in sent else ("alert", key, days)
    if days == 0:
        key = f"{end}:due"
        return None if key in sent else ("due", key, 0)
    # After the date: the first notice is always sent (even with reminders off, or
    # if the machine was off on the date); later ones every overdue_reminder_days.
    last = state.get("last_overdue", {}).get(str(end))
    every = schedule["overdue_reminder_days"]
    if last and (every <= 0 or (today - date.fromisoformat(last)).days < every):
        return None
    return ("overdue", f"{end}:overdue:{today}", -days)


MSG = {
    "pt-BR": {
        "subject_alert": "[PoC Huawei Cloud] Encerramento em {days} dia(s) - {company} - conta {account} - {date}",
        "subject_due": "[PoC Huawei Cloud] Encerramento programado para HOJE ({date}) - {company} - conta {account}",
        "subject_overdue": "[PoC Huawei Cloud] ATRASADO {days} dia(s): encerramento de {date} não concluído - {company}",
        "subject_test": "[PoC Huawei Cloud] Teste de e-mail do agendamento - {company}",
        "intro": "Aviso automático do kit de encerramento de PoC Huawei Cloud (versão {version}).",
        "facts": "Empresa: {company}\nAccount ID: {account}\nInício da PoC: {start}\n"
                 "Data programada de encerramento: {date} (fuso {tz})\nAvisos configurados: {alerts} dia(s) antes",
        "body_alert": "Faltam {days} dia(s) para o encerramento da PoC.\n\nNa data programada, um responsável "
                      "deverá executar o encerramento guiado (menu.py, passo 13). O processo EXCLUI de forma "
                      "permanente recursos e dados da conta PoC. Exporte para fora da conta, antes da data, "
                      "tudo o que precisar ser preservado e interrompa pipelines que criam recursos.",
        "body_due": "O encerramento da PoC está programado para HOJE.\n\nUm responsável deve abrir o menu.py e "
                    "executar o passo 13 (encerramento guiado): plano somente leitura, revisão, aceite de "
                    "execução, exclusão e auditoria. As credenciais são digitadas no momento e não são gravadas.",
        "body_overdue": "O encerramento previsto para {date} ainda não foi marcado como concluído "
                        "({days} dia(s) de atraso). Recursos da PoC podem continuar gerando cobrança.\n\n"
                        "Execute o passo 13 do menu.py ou, se o encerramento já ocorreu, marque como concluído "
                        "no passo 9.",
        "body_test": "Este é um e-mail de teste do agendamento. Se você o recebeu, os alertas automáticos "
                     "chegarão a este endereço.",
        "acceptance_ok": "Aceite do disclaimer: registrado em {when} por {name} <{email}>.",
        "acceptance_missing": "Aceite do disclaimer: PENDENTE. Registre-o no menu.py (passo 7) antes da data.",
        "postpone": "Para alterar a data, ajuste execution_date no agendamento (menu.py, passo 6); "
                    "um novo aceite será solicitado.",
        "footer": "Mensagem gerada automaticamente pelo agendador local. Não contém credenciais.\n"
                  "Material de apoio; não é uma publicação oficial da Huawei.",
    },
    "en": {
        "subject_alert": "[Huawei Cloud PoC] Teardown in {days} day(s) - {company} - account {account} - {date}",
        "subject_due": "[Huawei Cloud PoC] Teardown scheduled for TODAY ({date}) - {company} - account {account}",
        "subject_overdue": "[Huawei Cloud PoC] OVERDUE {days} day(s): teardown of {date} not completed - {company}",
        "subject_test": "[Huawei Cloud PoC] Schedule e-mail test - {company}",
        "intro": "Automatic notice from the Huawei Cloud PoC teardown kit (version {version}).",
        "facts": "Company: {company}\nAccount ID: {account}\nPoC start: {start}\n"
                 "Scheduled teardown date: {date} (time zone {tz})\nConfigured alerts: {alerts} day(s) before",
        "body_alert": "{days} day(s) left until the PoC teardown.\n\nOn the scheduled date, a responsible person "
                      "must run the guided teardown (menu.py, step 13). The process PERMANENTLY DELETES "
                      "resources and data in the PoC account. Before the date, export outside the account "
                      "everything that must be kept and stop pipelines that create resources.",
        "body_due": "The PoC teardown is scheduled for TODAY.\n\nA responsible person must open menu.py and run "
                    "step 13 (guided teardown): read-only plan, review, execution acceptance, deletion and "
                    "audit. Credentials are typed at that moment and are never stored.",
        "body_overdue": "The teardown scheduled for {date} has not been marked as completed "
                        "({days} day(s) overdue). PoC resources may still be billed.\n\n"
                        "Run step 13 in menu.py or, if the teardown already happened, mark it as completed "
                        "in step 9.",
        "body_test": "This is a schedule test e-mail. If you received it, automatic alerts will reach this address.",
        "acceptance_ok": "Disclaimer acceptance: recorded on {when} by {name} <{email}>.",
        "acceptance_missing": "Disclaimer acceptance: PENDING. Record it in menu.py (step 7) before the date.",
        "postpone": "To change the date, edit execution_date in the schedule (menu.py, step 6); "
                    "a new acceptance will be requested.",
        "footer": "Message generated automatically by the local scheduler. It contains no credentials.\n"
                  "Support material; not an official Huawei publication.",
    },
}


def all_recipients(schedule):
    seen, result = set(), []
    for group in ("customer", "partner", "support"):
        for e in schedule["recipients"].get(group, []):
            if e.lower() not in seen:
                seen.add(e.lower())
                result.append(e)
    return result


def acceptance_line(schedule):
    lang = schedule["language"]
    try:
        import acceptance
        rec = acceptance.latest(account_id=schedule["customer"]["account_id"],
                                execution_date=schedule["execution_date"])
    except Exception:
        rec = None
    if rec:
        return tr(MSG, lang, "acceptance_ok", when=rec["accepted_at_utc"], name=rec["name"], email=rec["email"])
    return tr(MSG, lang, "acceptance_missing")


def compose(schedule, kind, days):
    lang = schedule["language"]
    f = {"days": days, "company": schedule["customer"]["company"], "account": schedule["customer"]["account_id"],
         "date": schedule["execution_date"], "start": schedule["poc_start_date"], "tz": schedule["timezone"],
         "alerts": ", ".join(str(a) for a in sorted(schedule["alert_days_before"], reverse=True)),
         "version": KIT_VERSION}
    subject = tr(MSG, lang, f"subject_{kind}", **f)
    parts = [tr(MSG, lang, "intro", **f), tr(MSG, lang, f"body_{kind}", **f), tr(MSG, lang, "facts", **f),
             acceptance_line(schedule)]
    if kind != "test":
        parts.append(tr(MSG, lang, "postpone"))
    parts.append(tr(MSG, lang, "footer"))
    return subject, "\n\n".join(parts) + "\n"


def tick(schedule, today=None, sender=None, dry_run=False, out=print):
    """Send the pending notice, if any. Returns 0 (nothing/sent) or 2 (send failed)."""
    state = load_state()
    today = today or today_for(schedule)
    st = status(schedule, state, today)
    event = pending_event(schedule, state, today)
    if not event:
        out(json.dumps({"tick": "nothing_due", **st}, ensure_ascii=False))
        return 0
    kind, key, days = event
    subject, body = compose(schedule, kind, days)
    to = all_recipients(schedule)
    if dry_run:
        out(json.dumps({"tick": "dry_run", "kind": kind, "to": to, "subject": subject}, ensure_ascii=False))
        out(body)
        return 0
    try:
        (sender or notify.send)(schedule["smtp"], to, subject, body)
    except notify.NotifyError as exc:
        log_event("notice_failed", kind=kind, key=key, error=str(exc))
        out(json.dumps({"tick": "send_failed", "kind": kind, "error": str(exc)}, ensure_ascii=False))
        return 2
    state.setdefault("sent", {})[key] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if kind in ("due", "overdue"):
        state.setdefault("last_overdue", {})[schedule["execution_date"]] = today.isoformat()
    save_state(state)
    log_event("notice_sent", kind=kind, key=key, recipients=len(to))
    out(json.dumps({"tick": "sent", "kind": kind, "recipients": to, "subject": subject}, ensure_ascii=False))
    return 0


def mark_completed(schedule, note=""):
    state = load_state()
    state.setdefault("completed", {})[schedule["execution_date"]] = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "note": note}
    save_state(state)
    log_event("teardown_marked_completed", execution_date=schedule["execution_date"])


def send_test(schedule, sender=None):
    subject, body = compose(schedule, "test", 0)
    return (sender or notify.send)(schedule["smtp"], all_recipients(schedule), subject, body)


# ----------------------------------------------------------- OS scheduler
def task_marker():
    return "huawei-poc-cleanup-" + hashlib.sha256(str(ROOT).encode()).hexdigest()[:10]


def scheduler_commands(schedule, python=sys.executable, system=None):
    """Return (install, uninstall) descriptions for the current OS. Pure function."""
    system = system or platform.system()
    hour, minute = schedule["notify_time"].split(":")
    marker = task_marker()
    if system == "Windows":
        script = str(ROOT / "tools" / "poc_schedule.py")
        tr_arg = f'"{python}" "{script}" tick'
        install = ["schtasks", "/Create", "/F", "/SC", "DAILY", "/ST", f"{hour}:{minute}",
                   "/TN", marker, "/TR", tr_arg]
        uninstall = ["schtasks", "/Delete", "/F", "/TN", marker]
        return {"kind": "schtasks", "install": install, "uninstall": uninstall, "marker": marker}
    line = (f"{int(minute)} {int(hour)} * * * cd {shlex.quote(str(ROOT))} && {shlex.quote(python)} "
            f"tools/poc_schedule.py tick >> reports/schedule_cron.log 2>&1 # {marker}")
    return {"kind": "crontab", "line": line, "marker": marker}


def _crontab_lines():
    res = subprocess.run(["crontab", "-l"], capture_output=True, text=True, check=False)
    if res.returncode != 0:
        # 'no crontab for user' is the normal empty case.
        return []
    return res.stdout.splitlines()


def install(schedule, dry_run=False, out=print):
    (ROOT / "reports").mkdir(exist_ok=True, mode=0o700)
    cmds = scheduler_commands(schedule)
    if cmds["kind"] == "schtasks":
        out(" ".join(shlex.quote(c) for c in cmds["install"]))
        return 0 if dry_run else subprocess.run(cmds["install"], check=False).returncode
    lines = [l for l in _crontab_lines() if cmds["marker"] not in l] + [cmds["line"]]
    out(cmds["line"])
    if dry_run:
        return 0
    return subprocess.run(["crontab", "-"], input="\n".join(lines) + "\n", text=True, check=False).returncode


def uninstall(schedule=None, dry_run=False, out=print):
    cmds = scheduler_commands(schedule or {"notify_time": "09:00"})
    if cmds["kind"] == "schtasks":
        out(" ".join(shlex.quote(c) for c in cmds["uninstall"]))
        return 0 if dry_run else subprocess.run(cmds["uninstall"], check=False).returncode
    current = _crontab_lines()
    lines = [l for l in current if cmds["marker"] not in l]
    out(f"remove: {len(current) - len(lines)} line(s) with {cmds['marker']}")
    if dry_run or len(lines) == len(current):
        return 0
    return subprocess.run(["crontab", "-"], input="\n".join(lines) + ("\n" if lines else ""),
                          text=True, check=False).returncode


def installed():
    cmds = scheduler_commands({"notify_time": "09:00"})
    if cmds["kind"] == "schtasks":
        res = subprocess.run(["schtasks", "/Query", "/TN", cmds["marker"]], capture_output=True, check=False)
        return res.returncode == 0
    try:
        return any(cmds["marker"] in l for l in _crontab_lines())
    except FileNotFoundError:
        return False


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["status", "tick", "test-email", "install", "uninstall", "complete"])
    p.add_argument("--schedule", default=None)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--today", help="simulate a date (YYYY-MM-DD) for tick/status")
    args = p.parse_args(argv)
    try:
        if args.command == "uninstall" and not Path(args.schedule or SCHEDULE_FILE).is_file():
            return uninstall(None, args.dry_run)
        schedule = load(args.schedule)
        today = parse_date(args.today, "--today") if args.today else None
        if args.command == "status":
            st = status(schedule, load_state(), today or today_for(schedule))
            st["scheduler_installed"] = installed()
            st["pending_notice"] = (pending_event(schedule, load_state(), today or today_for(schedule)) or [None])[0]
            print(json.dumps(st, indent=2, ensure_ascii=False))
            return 0
        if args.command == "tick":
            return tick(schedule, today=today, dry_run=args.dry_run)
        if args.command == "test-email":
            sent = send_test(schedule)
            print(json.dumps({"test_email_sent_to": sent}, ensure_ascii=False))
            return 0
        if args.command == "install":
            return install(schedule, args.dry_run)
        if args.command == "uninstall":
            return uninstall(schedule, args.dry_run)
        if args.command == "complete":
            mark_completed(schedule, "marked via CLI")
            return 0
    except (ScheduleError, notify.NotifyError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
