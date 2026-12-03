"""Scheduling and alert tests: no SMTP server, no crontab changes."""
from datetime import date
import json
import unittest
from unittest.mock import patch

from helpers_sched import ACCOUNT, Sender, isolate, poc_schedule, notify, schedule


def d(text):
    return date.fromisoformat(text)


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = isolate(self)
        self.s = schedule()

    def test_user_example_alert_on_dec_31_for_jan_3(self):
        st = poc_schedule.status(self.s, {}, d("2026-12-31"))
        self.assertEqual((st["phase"], st["days_remaining"], st["alert_dates"]), ("alert", 3, ["2026-12-31"]))
        self.assertIsNone(poc_schedule.pending_event(self.s, {}, d("2026-12-30")))
        self.assertEqual(poc_schedule.pending_event(self.s, {}, d("2026-12-31"))[0], "alert")
        self.assertEqual(poc_schedule.pending_event(self.s, {}, d("2027-01-03"))[0], "due")
        self.assertEqual(poc_schedule.pending_event(self.s, {}, d("2027-01-04"))[0], "overdue")

    def test_tick_sends_each_notice_once_and_reminds_after_date(self):
        sender = Sender()
        out = []
        for day in ("2026-12-30", "2026-12-31", "2026-12-31", "2027-01-01", "2027-01-03", "2027-01-03",
                    "2027-01-04", "2027-01-04", "2027-01-05"):
            self.assertEqual(poc_schedule.tick(self.s, today=d(day), sender=sender, out=out.append), 0)
        self.assertEqual(len(sender.sent), 4)
        self.assertIn("Encerramento em 3 dia(s)", sender.sent[0]["subject"])
        self.assertIn("HOJE", sender.sent[1]["subject"])
        self.assertIn("ATRASADO", sender.sent[2]["subject"])
        self.assertIn("ATRASADO 2", sender.sent[3]["subject"])
        self.assertEqual(sender.sent[0]["to"], ["ti@cliente.example", "poc@parceiro.example",
                                                "atendimento@parceiro.example"])

    def test_multiple_alerts_and_catch_up_skips_stale_notices(self):
        s = schedule(alert_days_before=[7, 3, 1])
        sender = Sender()
        poc_schedule.tick(s, today=d("2026-12-27"), sender=sender, out=lambda *_: None)   # 7 days
        poc_schedule.tick(s, today=d("2027-01-02"), sender=sender, out=lambda *_: None)   # machine off 3-day: 1-day alert
        poc_schedule.tick(s, today=d("2027-01-02"), sender=sender, out=lambda *_: None)
        self.assertEqual([m["body"].split("\n\n")[1].split()[1] for m in sender.sent], ["7", "1"])
        fresh = Sender()
        isolate(self)  # new empty state: machine was off until after the date
        poc_schedule.tick(s, today=d("2027-01-06"), sender=fresh, out=lambda *_: None)
        self.assertEqual(len(fresh.sent), 1)
        self.assertIn("ATRASADO 3", fresh.sent[0]["subject"])

    def test_failed_send_is_retried_and_completed_stops_alerts(self):
        out = []
        self.assertEqual(poc_schedule.tick(self.s, today=d("2026-12-31"), sender=Sender(fail=True), out=out.append), 2)
        sender = Sender()
        poc_schedule.tick(self.s, today=d("2027-01-01"), sender=sender, out=out.append)
        self.assertEqual(len(sender.sent), 1)
        poc_schedule.mark_completed(self.s)
        poc_schedule.tick(self.s, today=d("2027-01-05"), sender=sender, out=out.append)
        self.assertEqual(len(sender.sent), 1)
        self.assertEqual(poc_schedule.status(self.s, poc_schedule.load_state(), d("2027-01-05"))["phase"], "completed")

    def test_dry_run_sends_nothing(self):
        out = []
        sender = Sender()
        poc_schedule.tick(self.s, today=d("2026-12-31"), sender=sender, dry_run=True, out=out.append)
        self.assertEqual(sender.sent, [])
        self.assertIsNone(poc_schedule.pending_event(self.s, {}, d("2026-12-30")))
        self.assertIn("dry_run", out[0])

    def test_english_messages(self):
        sender = Sender()
        poc_schedule.tick(schedule(language="en"), today=d("2027-01-03"), sender=sender, out=lambda *_: None)
        self.assertIn("TODAY", sender.sent[0]["subject"])
        self.assertIn("PENDING", sender.sent[0]["body"])

    def test_validation_rejects_bad_input(self):
        bad = [{"execution_date": "2026-12-01"}, {"alert_days_before": []}, {"alert_days_before": [90]},
               {"timezone": "Mars/Base"}, {"notify_time": "25:00"},
               {"customer": {"company": "X", "account_id": "short"}},
               {"recipients": {"customer": ["not-an-email"], "partner": ["a@b.co"]}},
               {"recipients": {"customer": ["a@b.co"], "partner": [], "support": []}},
               {"smtp": {"host": "smtp.x.com", "port": 25, "security": "none", "username": "", "from": "a@b.co"}},
               {"unknown": 1}]
        for change in bad:
            with self.assertRaises(poc_schedule.ScheduleError, msg=change):
                schedule(**change)

    def test_scheduler_commands_cron_and_windows(self):
        cron = poc_schedule.scheduler_commands(self.s, python="/x/.venv/bin/python", system="Linux")
        self.assertTrue(cron["line"].startswith("0 9 * * * cd "))
        self.assertIn("tools/poc_schedule.py tick", cron["line"])
        self.assertTrue(cron["line"].endswith(cron["marker"]))
        win = poc_schedule.scheduler_commands(self.s, python=r"C:\k\.venv\Scripts\python.exe", system="Windows")
        self.assertEqual(win["install"][:6], ["schtasks", "/Create", "/F", "/SC", "DAILY", "/ST"])
        self.assertIn("09:00", win["install"])
        self.assertIn("tick", win["install"][-1])

    def test_install_replaces_only_own_cron_line(self):
        calls = []

        def fake_run(cmd, **kw):
            calls.append((cmd, kw.get("input")))
            class R:  # noqa: D401
                returncode = 0
                stdout = "MAILTO=x\n5 5 * * * other-job\n1 1 * * * old # " + poc_schedule.task_marker() + "\n"
            return R()
        with patch.object(poc_schedule.subprocess, "run", fake_run), patch.object(poc_schedule, "platform") as pl:
            pl.system.return_value = "Linux"
            self.assertEqual(poc_schedule.install(self.s, out=lambda *_: None), 0)
        written = calls[-1][1]
        self.assertIn("other-job", written)
        self.assertNotIn("old #", written)
        self.assertEqual(written.count(poc_schedule.task_marker()), 1)

    def test_smtp_password_from_env_or_file_never_in_schedule(self):
        self.assertNotIn("password", json.dumps(self.s))
        with patch.dict("os.environ", {"POC_SMTP_PASSWORD": "env-secret"}):
            self.assertEqual(notify.smtp_password(), "env-secret")
        with patch.dict("os.environ", {}, clear=True):
            self.assertIsNone(notify.smtp_password())
            notify.save_smtp_password("file-secret")
            self.assertEqual(notify.smtp_password(), "file-secret")
            self.assertEqual(notify.SECRET_FILE.stat().st_mode & 0o777, 0o600)


class NotifyTests(unittest.TestCase):
    def test_starttls_login_and_attachments(self):
        isolate(self)
        events = []

        class FakeSMTP:
            def __init__(self, host, port, timeout): events.append(("connect", host, port))
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def ehlo(self): pass
            def starttls(self, context): events.append(("starttls",))
            def login(self, u, p): events.append(("login", u, p))
            def send_message(self, msg, to_addrs):
                events.append(("send", to_addrs, msg["Subject"], [a.get_filename() for a in msg.iter_attachments()]))
                return {}
        s = schedule()
        with patch.object(notify.smtplib, "SMTP", FakeSMTP), patch.dict("os.environ", {"POC_SMTP_PASSWORD": "pw"}):
            notify.send(s["smtp"], ["a@b.co"], "Assunto", "Corpo", cc=["c@d.co"],
                        attachments=[str(poc_schedule.ROOT / "schedule.example.json")])
        self.assertEqual(events[0], ("connect", "smtp.office365.com", 587))
        self.assertEqual(events[1], ("starttls",))
        self.assertEqual(events[2], ("login", "alertas@parceiro.example", "pw"))
        self.assertEqual(events[3][1], ["a@b.co", "c@d.co"])
        self.assertEqual(events[3][3], ["schedule.example.json"])

    def test_missing_password_and_plaintext_are_refused(self):
        isolate(self)
        s = schedule()
        with patch.dict("os.environ", {}, clear=True), patch.object(notify.smtplib, "SMTP"):
            with self.assertRaises(notify.NotifyError):
                notify.send(s["smtp"], ["a@b.co"], "x", "y")
        with self.assertRaises(notify.NotifyError):
            notify.send({**s["smtp"], "security": "none"}, ["a@b.co"], "x", "y")


if __name__ == "__main__":
    unittest.main()
