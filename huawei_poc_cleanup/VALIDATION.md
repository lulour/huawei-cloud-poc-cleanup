# Test kit validation - 2026-12-03

65 local tests passed: 31 for the cleanup engine, 4 for the helpers, 10 for the menu, 12 for scheduling/e-mail and 8 for the acceptance statement (version 1.1.0). Selfcheck of 50 adapters passed. Socket connections are blocked in the test process; no real credentials were used.

See docs/evidencias_locais/local_validation.json and local_validation.log (evidence of revision 1.0.1; run `python tools/check_local.py` to produce your own). The local check does not replace an integrated test on the account and certifies neither universal coverage nor zero cost.

Revision 1.0.1: 102 occurrences of adapter operations mapped to the HTTP metadata of the official SDKs. Five MaaS operations checked against the documentation and provided as separate Postman examples. Thirteen scenarios of the pre-request guard passed in a JavaScript VM with a simulated Postman context; no real requests.

Version 1.1.0: besides the tests with a simulated SMTP server, sending was exercised against a real local SMTP server with implicit TLS and login: test e-mail, alert on 2026-12-31 for the date 2027-01-03, same-day notice, overdue reminder, refusal of a wrong password with a new attempt, and delivery of the acceptance receipt with the JSON/Markdown attachments. No e-mail was sent to external providers and no real crontab/Task Scheduler entry was installed.

Portuguese version: VALIDACAO.md.
