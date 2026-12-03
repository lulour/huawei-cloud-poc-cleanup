"""Offline tests for menu.py: no credentials, no subprocess to the cloud."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cleanup
import menu


def plan(**kw):
    base = {"created_at": datetime.now(timezone.utc).isoformat(), "version": cleanup.VERSION,
            "subscription_action": "report", "errors": [], "resources": [], "domain_id": "a" * 32}
    base.update(kw)
    return base


class MenuTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = patch.object(menu, "STATE_FILE", Path(tmp.name) / "menu_state.json")
        patcher.start()
        self.addCleanup(patcher.stop)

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
        self.assertTrue(any("versão" in i for i in menu.plan_findings(plan(version="1.0.1"), cfg)[0]))
        self.assertTrue(any("subscription_action" in i for i in
                            menu.plan_findings(plan(subscription_action="unsubscribe"), cfg)[0]))
        self.assertTrue(any("não verificada" in i for i in
                            menu.plan_findings(plan(errors=[{"kind": "cfw.firewalls"}]), cfg)[0]))

    def test_destructive_step_refused_without_interactive_menu(self):
        with patch.object(menu, "run", side_effect=AssertionError("must not run")), \
             patch("builtins.input", side_effect=AssertionError("must not prompt")):
            self.assertEqual(menu.main(["--run", "8"]), 2)
        self.assertEqual(menu.load_state()["8"]["status"], "cancelado")

    def test_apply_aborts_on_wrong_account_or_phrase_before_subprocess(self):
        files = {"config.json": {"subscription_action": "report", "plan_max_age_hours": 24}, "plan.json": plan()}
        with patch.object(menu, "require_file"), patch.object(menu, "read_json", side_effect=lambda p: files[p]), \
             patch.object(menu, "run", side_effect=AssertionError("must not run")) as run:
            with patch("builtins.input", side_effect=["b" * 32]):
                with self.assertRaises(menu.Abort):
                    menu.step_apply()
            with patch("builtins.input", side_effect=["a" * 32, "confirmo"]):
                with self.assertRaises(menu.Abort):
                    menu.step_apply()
            run.assert_not_called()

    def test_apply_passes_confirmed_account_to_cloud_session(self):
        files = {"config.json": {"subscription_action": "report", "plan_max_age_hours": 24}, "plan.json": plan()}
        with patch.object(menu, "require_file"), patch.object(menu, "read_json", side_effect=lambda p: files[p]), \
             patch.object(menu, "run", return_value=0) as run, \
             patch("builtins.input", side_effect=["a" * 32, menu.APPLY_PHRASE]):
            self.assertEqual(menu.step_apply(), 0)
        cmd = [str(c) for c in run.call_args[0][0]]
        self.assertIn("tools/cloud_session.py", cmd)
        self.assertEqual(cmd[cmd.index("--confirm-domain") + 1], "a" * 32)
        self.assertNotIn("--allow-incomplete-inventory", cmd)

    def test_failed_step_status_is_recorded(self):
        with patch.object(menu, "run", return_value=1):
            self.assertFalse(menu.execute(1, {}, interactive=False))
        self.assertEqual(menu.load_state()["1"], {**menu.load_state()["1"], "status": "falhou", "exit_code": 1})


if __name__ == "__main__":
    unittest.main()
