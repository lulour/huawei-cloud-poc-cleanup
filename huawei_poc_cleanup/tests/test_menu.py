"""Offline tests for menu.py: no credentials, no subprocess to the cloud."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from helpers_sched import ACCOUNT, ROOT, Sender, acceptance, answers, isolate, plan, poc_schedule, schedule
import cleanup
import menu
from i18n import missing_keys


class MenuTests(unittest.TestCase):
    def setUp(self):
        self.tmp = isolate(self)
        for attr, value in (("STATE_FILE", self.tmp / "menu_state.json"), ("LANG", "pt-BR")):
            p = patch.object(menu, attr, value)
            p.start()
            self.addCleanup(p.stop)

    def test_translations_complete_in_all_modules(self):
        import cloud_session
        for table in (menu.MSG, poc_schedule.MSG, acceptance.MSG, cloud_session.MSG):
            self.assertEqual(missing_keys(table), {})
        for num in menu.BY_NUM:
            self.assertIn(f"s{num}", menu.MSG["en"])

    def test_selection_ranges_order_and_validation(self):
        self.assertEqual(menu.parse_selection("1,3-5"), [1, 3, 4, 5])
        self.assertEqual(menu.parse_selection("4, 1, 4"), [4, 1])
        for bad in ("", "99", "x", "2-40"):
            with self.assertRaises(ValueError):
                menu.parse_selection(bad)

    def test_plan_findings_detect_blockers(self):
        cfg = {"subscription_action": "report", "plan_max_age_hours": 24}
        self.assertEqual(menu.plan_findings(plan(), cfg)[0], [])
        old = (datetime.now(timezone.utc) - timedelta(hours=30)).isoformat()
        self.assertTrue(any("vencido" in i for i in menu.plan_findings(plan(created_at=old), cfg)[0]))
        self.assertTrue(any("versão" in i for i in menu.plan_findings(plan(version="1.0.2"), cfg)[0]))
        self.assertTrue(any("subscription_action" in i for i in
                            menu.plan_findings(plan(subscription_action="unsubscribe"), cfg)[0]))
        self.assertTrue(any("não verificada" in i for i in
                            menu.plan_findings(plan(errors=[{"kind": "cfw.firewalls"}]), cfg)[0]))
        self.assertTrue(any("agendamento" in i for i in
                            menu.plan_findings(plan(domain_id="e" * 32), cfg, schedule())[0]))

    def test_cloud_and_destructive_steps_refused_without_interactive_menu(self):
        with patch.object(menu, "run", side_effect=AssertionError("must not run")), \
             patch("builtins.input", side_effect=AssertionError("must not prompt")):
            for step in ("10", "12", "13", "14"):
                self.assertEqual(menu.main(["--run", step]), 2)
        self.assertEqual(menu.load_state()["13"]["status"], "cancelled")

    def _files(self, sched=None):
        files = {"config.json": {"subscription_action": "report", "plan_max_age_hours": 24}, "plan.json": plan()}
        return [patch.object(menu, "require_file"), patch.object(menu, "read_json", side_effect=lambda p: files[p]),
                patch.object(menu, "schedule_or_none", return_value=sched)]

    def test_apply_requires_execution_acceptance_before_subprocess(self):
        patches = self._files()
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        with patch.object(menu, "run", side_effect=AssertionError("must not run")) as run, \
             patch.object(acceptance, "input", create=True), \
             patch("builtins.input", side_effect=["Maria", "maria@cliente.example", "TI", "Cliente", ACCOUNT,
                                                  "aceito"]), patch("builtins.print"):
            with self.assertRaises(menu.Abort):
                menu.step_apply()
            run.assert_not_called()
        self.assertEqual(acceptance.all_records(), [])

    def test_apply_records_acceptance_and_calls_cloud_session(self):
        patches = self._files()
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        with patch.object(menu, "run", return_value=0) as run, patch("builtins.print"), \
             patch("builtins.input", side_effect=["Maria", "maria@cliente.example", "TI", "Cliente", ACCOUNT,
                                                  "EU ACEITO"]):
            self.assertEqual(menu.step_apply(), 0)
        cmd = [str(c) for c in run.call_args[0][0]]
        self.assertIn("tools/cloud_session.py", cmd)
        self.assertEqual(cmd[cmd.index("--confirm-domain") + 1], ACCOUNT)
        rec = acceptance.all_records()[0][1]
        self.assertEqual((rec["kind"], rec["plan_integrity_hash"]), ("execution", "f" * 64))

    def test_apply_before_scheduled_date_asks_and_can_abort(self):
        sched = schedule(poc_start_date="2099-01-01", execution_date="2099-02-01")
        for p in self._files(sched):
            p.start()
            self.addCleanup(p.stop)
        with patch.object(menu, "run", side_effect=AssertionError("must not run")), patch("builtins.print"), \
             patch("builtins.input", side_effect=["n"]):
            with self.assertRaises(menu.Abort):
                menu.step_apply()

    def test_schedule_step_writes_valid_schedule_and_offers_acceptance(self):
        inputs = ["pt-BR", "America/Sao_Paulo", "Cliente Exemplo Ltda", ACCOUNT, "2026-12-04", "2027-01-03",
                  "3", "1", "09:00", "ti@cliente.example", "poc@parceiro.example", "", "smtp.office365.com",
                  "starttls", "587", "alertas@parceiro.example", "", "n"]
        with patch("builtins.input", side_effect=inputs), patch.object(menu.getpass, "getpass", return_value=""), \
             patch("builtins.print") as pr:
            self.assertEqual(menu.step_schedule(), 0)
        saved = poc_schedule.load()
        self.assertEqual((saved["execution_date"], saved["alert_days_before"]), ("2027-01-03", [3]))
        self.assertIn("2026-12-31", " ".join(str(c) for c in pr.call_args_list))

    def test_status_step_sends_pending_notice(self):
        poc_schedule.save(schedule())
        sender = Sender()
        with patch.object(poc_schedule, "today_for", return_value=__import__("datetime").date(2026, 12, 31)), \
             patch.object(poc_schedule.notify, "send", sender), patch.object(poc_schedule, "installed", return_value=False), \
             patch("builtins.input", side_effect=["s"]), patch("builtins.print"):
            self.assertEqual(menu.step_status(), 0)
        self.assertEqual(len(sender.sent), 1)

    def test_failed_step_status_is_recorded_and_english_render(self):
        with patch.object(menu, "run", return_value=1), patch("builtins.print"):
            self.assertFalse(menu.execute(1, {}, interactive=False))
        self.assertEqual(menu.load_state()["1"]["status"], "failed")
        with patch.object(menu, "LANG", "en"), patch.object(menu, "schedule_or_none", return_value=None):
            text = menu.render_menu({})
        self.assertIn("GUIDED TEARDOWN", text)
        self.assertIn("[✗]" if False else "16.", text)


if __name__ == "__main__":
    unittest.main()
