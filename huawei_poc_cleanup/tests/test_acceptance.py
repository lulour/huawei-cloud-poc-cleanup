"""Disclaimer acceptance tests: records, tamper detection, delivery and apply guard."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from helpers_sched import ACCOUNT, ROOT, Sender, acceptance, answers, isolate, plan, schedule


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = isolate(self)
        self.s = schedule()

    def test_record_contains_identity_schedule_and_disclaimer_hash(self):
        rec = acceptance.build("setup", "pt-BR", answers(), schedule=self.s, subscription_action="report")
        text = (ROOT / "docs" / "DISCLAIMER.pt-BR.md").read_text(encoding="utf-8")
        import hashlib
        self.assertEqual(rec["disclaimer_sha256"], hashlib.sha256(text.encode()).hexdigest())
        self.assertEqual((rec["execution_date"], rec["account_id"], rec["kind"]), ("2027-01-03", ACCOUNT, "setup"))
        self.assertTrue(acceptance.verify(rec))
        tampered = {**rec, "execution_date": "2027-02-01"}
        self.assertFalse(acceptance.verify(tampered))

    def test_wrong_phrase_account_or_email_records_nothing(self):
        for bad in (answers(phrase="aceito"), answers(account_id="f" * 32), answers(email="maria"), answers(name="")):
            with self.assertRaises(acceptance.AcceptanceError):
                acceptance.build("setup", "pt-BR", bad, schedule=self.s)
        with self.assertRaises(acceptance.AcceptanceError):
            acceptance.build("execution", "pt-BR", answers(), schedule=self.s)  # no plan
        with self.assertRaises(acceptance.AcceptanceError):
            acceptance.build("execution", "pt-BR", answers(), plan=plan(domain_id="e" * 32))
        self.assertFalse(acceptance.ACCEPT_DIR.exists())

    def test_interactive_saves_json_md_and_emails_partner_and_support(self):
        sender = Sender()
        inputs = iter(["Maria Cliente", "maria@cliente.example", "Gerente de TI", "", "", "EU ACEITO"])
        out = []
        rec, paths = acceptance.interactive("setup", "pt-BR", schedule=self.s, input_fn=lambda _: next(inputs),
                                            out=out.append, sender=sender)
        self.assertIn("TERMO DE CIÊNCIA E ACEITE", "\n".join(out))
        self.assertEqual([p.suffix for p in paths], [".json", ".md"])
        self.assertEqual(json.loads(paths[0].read_text(encoding="utf-8")), rec)
        self.assertIn("TERMO DE CIÊNCIA", paths[1].read_text(encoding="utf-8"))
        mail = sender.sent[0]
        self.assertEqual(mail["to"], ["poc@parceiro.example", "atendimento@parceiro.example"])
        self.assertEqual(mail["cc"], ["ti@cliente.example", "maria@cliente.example"])
        self.assertEqual(mail["attachments"], [p.name for p in paths])
        self.assertEqual(acceptance.latest(ACCOUNT, execution_date="2027-01-03", kind="setup")["name"], "Maria Cliente")
        self.assertIsNone(acceptance.latest(ACCOUNT, execution_date="2027-02-01", kind="setup"))

    def test_english_and_failed_email_keeps_files(self):
        s = schedule(language="en")
        inputs = iter(["John Doe", "john@cliente.example", "CTO", "", "", "I ACCEPT"])
        out = []
        rec, paths = acceptance.interactive("setup", "en", schedule=s, input_fn=lambda _: next(inputs),
                                            out=out.append, sender=Sender(fail=True))
        self.assertIn("STATEMENT OF AWARENESS", "\n".join(out))
        self.assertTrue(all(p.is_file() for p in paths))
        self.assertIn("was not sent", out[-1])

    def test_execution_acceptance_bound_to_plan_and_24h(self):
        p = plan()
        plan_path = self.tmp / "plan.json"
        plan_path.write_text(json.dumps(p))
        with self.assertRaises(acceptance.AcceptanceError):
            acceptance.require_execution(ACCOUNT, plan_path)
        rec = acceptance.build("execution", "pt-BR", answers(), schedule=self.s, plan=p)
        acceptance.save(rec)
        self.assertEqual(acceptance.require_execution(ACCOUNT, plan_path)["plan_integrity_hash"], "f" * 64)
        plan_path.write_text(json.dumps({**p, "integrity_hash": "a" * 64}))
        with self.assertRaises(acceptance.AcceptanceError):
            acceptance.require_execution(ACCOUNT, plan_path)
        plan_path.write_text(json.dumps(p))
        old = acceptance.build("execution", "pt-BR", answers(), plan=p,
                               now=datetime.now(timezone.utc) - timedelta(hours=30))
        for f in acceptance.ACCEPT_DIR.glob("*"):
            f.unlink()
        acceptance.save(old)
        with self.assertRaises(acceptance.AcceptanceError):
            acceptance.require_execution(ACCOUNT, plan_path)

    def test_same_second_records_do_not_overwrite(self):
        now = datetime.now(timezone.utc)
        a = acceptance.save(acceptance.build("setup", "pt-BR", answers(), schedule=self.s, now=now))
        b = acceptance.save(acceptance.build("setup", "pt-BR", answers(name="Outra Pessoa"), schedule=self.s, now=now))
        self.assertNotEqual(a[0], b[0])
        self.assertEqual(len(acceptance.all_records()), 2)


class CloudSessionAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = isolate(self)
        import importlib.util
        spec = importlib.util.spec_from_file_location("cloud_session", ROOT / "tools" / "cloud_session.py")
        self.cs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.cs)
        self.cfg = self.tmp / "config.json"
        self.cfg.write_text("{}")
        self.plan = self.tmp / "plan.json"
        self.plan.write_text(json.dumps(plan()))
        self.args = ["apply", "--config", str(self.cfg), "--plan", str(self.plan),
                     "--confirm-domain", ACCOUNT, "--acknowledge-data-loss"]

    def test_apply_refused_without_execution_acceptance_before_prompting(self):
        with patch("builtins.input", side_effect=AssertionError("must not prompt")), patch("sys.stderr"), \
             patch.object(self.cs.subprocess, "run", side_effect=AssertionError("must not run")):
            with self.assertRaises(SystemExit) as ex:
                self.cs.main(self.args)
        self.assertEqual(ex.exception.code, 2)

    def test_apply_runs_with_valid_execution_acceptance(self):
        acceptance.save(acceptance.build("execution", "pt-BR", answers(), plan=plan()))
        with patch("builtins.input", return_value=ACCOUNT), \
             patch.object(self.cs.getpass, "getpass", side_effect=["ak", "sk", ""]), \
             patch.object(self.cs.subprocess, "run") as run, patch("builtins.print"):
            run.return_value.returncode = 0
            self.assertEqual(self.cs.main(self.args), 0)
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[2], "apply")
        self.assertIn("--acknowledge-data-loss", cmd)


if __name__ == "__main__":
    unittest.main()
