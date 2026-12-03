"""Shared fixtures for schedule/acceptance/menu tests (no network, temp dirs only)."""
from contextlib import ExitStack
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import acceptance  # noqa: E402
import notify  # noqa: E402
import poc_schedule  # noqa: E402

ACCOUNT = "0123456789abcdef0123456789abcdef"


def schedule(**kw):
    base = json.loads((ROOT / "schedule.example.json").read_text(encoding="utf-8"))
    base.update(kw)
    return poc_schedule.validate(base)


def isolate(testcase):
    """Redirect every file the tools write to a temporary directory."""
    tmp = tempfile.TemporaryDirectory()
    testcase.addCleanup(tmp.cleanup)
    d = Path(tmp.name)
    stack = ExitStack()
    testcase.addCleanup(stack.close)
    for obj, attr, value in (
            (poc_schedule, "SCHEDULE_FILE", d / "schedule.json"),
            (poc_schedule, "STATE_FILE", d / "reports" / "schedule_state.json"),
            (poc_schedule, "EVENTS_FILE", d / "reports" / "schedule_events.jsonl"),
            (acceptance, "ACCEPT_DIR", d / "acceptances"),
            (acceptance, "DELIVERY_LOG", d / "reports" / "acceptance_delivery.jsonl"),
            (notify, "SECRET_FILE", d / "secrets" / "smtp_password")):
        stack.enter_context(patch.object(obj, attr, value))
    return d


class Sender:
    """Captures e-mails instead of talking to an SMTP server."""
    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def __call__(self, smtp, to, subject, body, cc=None, attachments=()):
        if self.fail:
            raise notify.NotifyError("SMTP failure: SMTPConnectError")
        self.sent.append({"to": list(to), "cc": list(cc or []), "subject": subject, "body": body,
                          "attachments": [Path(a).name for a in attachments]})
        return list(to) + list(cc or [])


def answers(lang="pt-BR", **kw):
    base = {"name": "Maria Cliente", "email": "maria@cliente.example", "role": "Gerente de TI",
            "company": "Cliente Exemplo Ltda", "account_id": ACCOUNT, "phrase": acceptance.PHRASE[lang]}
    base.update(kw)
    return base


def plan(**kw):
    from datetime import datetime, timezone
    import cleanup
    base = {"created_at": datetime.now(timezone.utc).isoformat(), "version": cleanup.VERSION,
            "subscription_action": "report", "errors": [], "resources": [{"kind": "ecs.servers", "id": "vm"}],
            "domain_id": ACCOUNT, "integrity_hash": "f" * 64}
    base.update(kw)
    return base
