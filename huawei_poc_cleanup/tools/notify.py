"""E-mail delivery over SMTP (TLS required). Standard library only.

The SMTP password is never stored in schedule.json. It is read, in order, from:
  1. environment variable POC_SMTP_PASSWORD;
  2. file secrets/smtp_password (created by the menu with 0600 permissions).
The file is needed when the daily scheduler (cron / Task Scheduler) sends alerts
unattended. Use an app-specific password whenever the provider supports it.
"""
from __future__ import annotations

from email.message import EmailMessage
from email.utils import formatdate, make_msgid
import mimetypes
import os
from pathlib import Path
import re
import smtplib
import ssl

ROOT = Path(__file__).resolve().parents[1]
SECRET_FILE = ROOT / "secrets" / "smtp_password"
EMAIL_RE = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[A-Za-z]{2,}")


class NotifyError(Exception):
    pass


def valid_email(value: str) -> bool:
    return bool(EMAIL_RE.fullmatch(value or ""))


def smtp_password() -> str | None:
    env = os.environ.get("POC_SMTP_PASSWORD")
    if env:
        return env
    if SECRET_FILE.is_file():
        return SECRET_FILE.read_text(encoding="utf-8").strip() or None
    return None


def save_smtp_password(password: str) -> Path:
    SECRET_FILE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = SECRET_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        os.chmod(tmp, 0o600)
        f.write(password)
    tmp.replace(SECRET_FILE)
    return SECRET_FILE


def smtp_configured(smtp: dict | None) -> bool:
    return bool(smtp and smtp.get("host") and smtp.get("from"))


def build_message(smtp: dict, to: list, subject: str, body: str, cc=None, attachments=()):
    msg = EmailMessage()
    msg["From"] = smtp["from"]
    msg["To"] = ", ".join(to)
    if cc:
        msg["Cc"] = ", ".join(cc)
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="huawei-poc-cleanup.local")
    msg.set_content(body)
    for path in attachments:
        path = Path(path)
        ctype, _ = mimetypes.guess_type(path.name)
        maintype, subtype = (ctype or "application/octet-stream").split("/", 1)
        msg.add_attachment(path.read_bytes(), maintype=maintype, subtype=subtype, filename=path.name)
    return msg


def send(smtp: dict, to: list, subject: str, body: str, cc=None, attachments=(), timeout=30):
    """Send one message. Raises NotifyError with a message free of secrets."""
    if not smtp_configured(smtp):
        raise NotifyError("SMTP not configured (smtp.host / smtp.from)")
    recipients = [r for r in list(to) + list(cc or []) if r]
    if not recipients:
        raise NotifyError("no recipients")
    bad = [r for r in recipients if not valid_email(r)]
    if bad:
        raise NotifyError(f"invalid e-mail address(es): {bad}")
    msg = build_message(smtp, list(to), subject, body, cc=cc, attachments=attachments)
    security = smtp.get("security", "starttls")
    port = int(smtp.get("port") or (465 if security == "ssl" else 587))
    context = ssl.create_default_context()
    try:
        if security == "ssl":
            server = smtplib.SMTP_SSL(smtp["host"], port, timeout=timeout, context=context)
        elif security == "starttls":
            server = smtplib.SMTP(smtp["host"], port, timeout=timeout)
        else:
            raise NotifyError("smtp.security must be 'starttls' or 'ssl' (plain text is not allowed)")
        with server:
            if security == "starttls":
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
            user = smtp.get("username")
            if user:
                password = smtp_password()
                if not password:
                    raise NotifyError("SMTP password not found (POC_SMTP_PASSWORD or secrets/smtp_password)")
                server.login(user, password)
            refused = server.send_message(msg, to_addrs=recipients)
            if refused:
                raise NotifyError(f"recipients refused: {sorted(refused)}")
    except NotifyError:
        raise
    except (smtplib.SMTPException, OSError) as exc:
        # Exception text can echo server banners; keep only the type and SMTP code.
        code = getattr(exc, "smtp_code", None)
        raise NotifyError(f"SMTP failure: {type(exc).__name__}" + (f" code={code}" if code else "")) from None
    return recipients
