# Start here

**Recommended shortcut:** run `python menu.py --lang en` and pick the steps in the menu. Typical sequence for a 30-day PoC:

- **At the start of the PoC:** steps `1-5` (checks and `config.json`), `6` (teardown date, alerts and e-mails), `7` (acceptance statement, sent to the partner/support) and `8` (daily scheduler and test e-mail).
- **During the PoC:** alerts arrive by e-mail on the configured date (e.g. 2026-12-31 for a teardown on 2027-01-03). Step `9` shows the status.
- **On the scheduled date:** step `13`, the guided teardown (plan, review, new acceptance, deletion and audit).

The manual sequence below remains valid.

1. Read docs/TEST_MANUAL.en.md (the PDF/Word manuals are in Portuguese).
2. Create the Python environment and install requirements.txt for your system.
3. Run `python tools/check_integrity.py` before changing distributed files.
4. Run `python tools/check_local.py`: 65 tests and selfcheck expected to pass.
5. Practice with `python tools/review_report.py examples/report_demo.json`.
6. Copy config.example.json to config.json and keep subscription_action=report for the first test.
7. Generate the inventory only: `python tools/cloud_session.py plan --lang en`.
8. Review the plan, the pending items and the coverage matrix before deciding on apply.
9. To schedule: copy schedule.example.json to schedule.json, adjust dates/e-mails/SMTP (set `"language": "en"` for English e-mails), record the acceptance with `python tools/acceptance.py accept` and install the scheduler with `python tools/poc_schedule.py install`.
10. On the scheduled date: `python tools/cloud_session.py guided --lang en` (plan, review, execution acceptance, deletion and audit).

The python commands assume the virtual-environment Python. On Windows you can use `.\.venv\Scripts\python.exe`; on Linux/macOS, `.venv/bin/python`.

The apply command deletes resources and data of the PoC account. There is no filter by tag or by a single resource. This version does not universally cover every Huawei Cloud product. The engine was not tested on a real account while the kit was prepared. Messages printed by the engine itself (`cleanup.py`) remain in Portuguese.

Portuguese version: COMECE_AQUI.md.

## MaaS

Read docs/MAAS_REFERENCE.en.md and import the files in postman/ if you want to test MaaS management. The collection is separate from the engine: it is not called automatically by cleanup.py. Queries are read-only; changes are blocked by default.
