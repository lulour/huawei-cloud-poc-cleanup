# Huawei Cloud: test manual

Test and operation kit for the PoC teardown script

Prepared for Luciano Lourenço on 2026-12-03. Cleanup engine: version 1.1.0. Intended use: international public Huawei Cloud, on a dedicated PoC account. Portuguese version: MANUAL_TESTES.md (PDF/Word in Portuguese).

Start with the local tests and the read-only inventory. Run the deletion only when every resource of the account can be discarded. This script acts on the discovered projects and regions; it offers no filter by tag, name or single resource.

## About this document

This support guide follows the organization of procedures and API references of the Huawei documentation: description, restrictions, prerequisites, procedure, expected result and verification. The references and the validation level are in REFERENCIAS_HUAWEI.csv. This material is not an official Huawei publication.

The adapter calls were related to the models and HTTP metadata of the official SDKs, without cloud access. The MaaS APIs were checked on official pages and provided as separate examples. Documentary checking does not prove availability, permission or real execution on the account.

## 1. What this kit lets you test

The kit gathers the cleanup engine, the operation catalog, pinned dependencies, configuration examples, fictitious reports, automated tests and helper tools. Version 1.1.0 adds the teardown schedule with e-mail alerts, the acceptance statement and the guided teardown. The helpers make installing, testing and reading the evidence easier.

There are 50 inventory adapters in the catalog: 49 have an automatic action and the HSS quota adapter is audit-only. OBS and subscriptions have additional specific handling. The exact coverage is in coverage.csv and coverage.json. The package does not universally cover every Huawei Cloud product and does not certify zero cost.

| Stage | Reaches the cloud? | Changes cloud resources? | When to run |
| --- | --- | --- | --- |
| Integrity, local tests and fictitious example | No | No | First, without credentials |
| Schedule, acceptance and e-mail alerts | No (SMTP only) | No | At the start of the PoC |
| plan | Yes | No | To discover and review the targets |
| apply / guided | Yes | Yes | Only on the entirely disposable account, on the scheduled date |
| audit | Yes | No | To check what remained |

The workflow is: verify the package, install dependencies, test locally, schedule and accept, generate the plan, review, delete and audit. Fill in docs/TEST_CHECKLIST.en.csv to record the result of each stage.

## 2. Files and requirements

| File or folder | Purpose |
| --- | --- |
| cleanup.py and catalog.py | Cleanup engine and explicit operation catalog |
| menu.py | Interactive menu (pt-BR/en) with the 16 steps of this manual, status and confirmations |
| schedule.example.json | Schedule template: dates, alerts, recipients and SMTP |
| tools/poc_schedule.py | Date control, e-mail alerts and daily OS scheduler |
| tools/acceptance.py | Display of the statement, recording and sending of the acceptance |
| tools/notify.py and tools/i18n.py | SMTP sending with TLS and Portuguese/English texts |
| docs/DISCLAIMER.en.md and docs/DISCLAIMER.pt-BR.md | Statement of awareness and acceptance (template for legal review) |
| requirements.txt | Dependency versions used in the validation |
| config.example.json | Initial configuration, with subscriptions in report mode |
| config.unsubscribe.example.json | Example that requests full cancellation during apply |
| tools/check_integrity.py | Checks distributed files against SHA256SUMS.json |
| tools/check_local.py | Runs tests and selfcheck with network connections blocked |
| tools/cloud_session.py | Asks for hidden credentials and runs plan, apply, audit or guided |
| tools/review_report.py | Summarizes a local JSON without reaching the cloud |
| tests/ | 31 engine tests, 4 helper tests, 10 menu tests, 12 schedule tests and 8 acceptance tests |
| examples/ | Fictitious report and explanation to practice reading |
| docs/ | Manuals, checklists, operation map, disclaimer and local evidence |
| postman/ | Collection of 5 MaaS operations and environment without credentials |
| docs/OPERACOES_SDK_HUAWEI.csv | HTTP method and URI of 102 adapter operation occurrences |
| coverage.csv and coverage.json | Exact coverage matrix and known gaps |
| README.en.md and VALIDATION.md | Technical reference and validation result |
| SHA256SUMS.json | Integrity hashes of the distributed files |

Use Python 3.10 or later. The commands in this manual must be run in the folder that contains cleanup.py. Installation needs access to the Python package repository; plan, apply and audit need HTTPS to the Huawei Cloud endpoints; alerts need access to the SMTP server. The local tests need neither credentials nor cloud access after installation.

Run the program on your computer or on a machine outside the set that will be deleted. Do not use an ECS that the teardown plan itself intends to delete. Keep the terminal open until completion and do not run two teardowns at the same time on the same account. For scheduled alerts, the machine must be on at the daily time.

## 3. Installation on Windows and PowerShell

Extract the ZIP. Open PowerShell in the huawei_poc_cleanup folder that contains cleanup.py. Check Python and create the virtual environment:

```powershell
py -3 --version
py -3 -m venv .venv
.\.venv\Scripts\python.exe tools\check_integrity.py
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The integrity check is expected to return passed=true. The virtual environment does not need to be activated: the examples call its executable directly. This also avoids depending on the PowerShell script execution policy.

After installation:

```powershell
.\.venv\Scripts\python.exe tools\check_local.py
.\.venv\Scripts\python.exe tools\review_report.py examples\report_demo.json
.\.venv\Scripts\python.exe menu.py --lang en
```

If the py command does not exist, try python --version. With Python 3.10+ available, replace only the first two commands with python --version and python -m venv .venv. If neither exists, install Python before continuing.

## 4. Installation on Linux or macOS

Extract the ZIP and enter the huawei_poc_cleanup folder. The examples also skip activating the virtual environment:

```bash
python3 --version
python3 -m venv .venv
.venv/bin/python tools/check_integrity.py
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python tools/check_local.py
.venv/bin/python tools/review_report.py examples/report_demo.json
.venv/bin/python menu.py --lang en
```

In the following sections, commands with python assume the virtual-environment executable. On Windows, use .\.venv\Scripts\python.exe; on Linux/macOS, use .venv/bin/python. If you prefer to activate the environment, python can be used directly.

## 5. Local tests and expected results

tools/check_local.py blocks socket connection attempts in the test process and removes the credential variables used by the engine during that run. The cloud-session tests simulate the child process, and the e-mail tests simulate the SMTP server; they call neither Huawei Cloud nor a mail provider.

The expected result for this version is:

```json
{
  "network_connections_blocked": true,
  "uses_real_credentials": false,
  "tests_run": 65,
  "failures": 0,
  "errors": 0,
  "skipped": 0,
  "sdk_selfcheck_exit_code": 0,
  "passed": true
}
```

The program writes local_validation.json and local_validation.log to a new reports/offline_<date> folder. The kit includes the evidence of the validation performed during preparation in docs/evidencias_locais. Run it again on your computer to produce your own evidence.

The selfcheck validates operations, models and response paths declared in the SDKs. It does not show that the API is available in your region or that your credential has permission. The simulated tests do not replace an integrated test on the account either.

To run the checks separately:

```bash
python cleanup.py selfcheck
python -m unittest discover -s tests -v
python cleanup.py --help
```

The fictitious example contains 3 resources: an ECS, an EVS volume and an OBS bucket. There is 1 unverified CFW query and zero_cost_certified=false. It does not represent your account, contains no credentials and is not a plan accepted for deletion.

## 6. Configuration, identity and permissions

For the first test, keep subscription_action=report in config.json. This lists subscriptions without cancelling them; during apply, technical resources remain subject to deletion.

| Field | Use and initial value |
| --- | --- |
| domain_id | Account ID of the PoC account. May stay empty when using cloud_session.py |
| subscription_action | report, disable_auto_renew or unsubscribe; start with report |
| page_size | 100 records per page, within the limit accepted by the engine |
| phase_timeout_seconds | 900 seconds as a reference wait per phase |
| poll_seconds | 15 seconds between checks of a phase |
| plan_max_age_hours | 24 hours of plan validity |
| extra_projects | Mappings of custom projects without a recognized region |
| endpoint_overrides | Officially published endpoints for region/service adjustments |

The Account ID identifies the account/domain. It is neither the Project ID nor the Enterprise Project ID. The cloud_session.py helper asks for this identifier, AK, SK and, if applicable, the Security Token. Keys are typed hidden in an interactive terminal. Do not run the prompts in a notebook or terminal without hidden input.

Credentials are passed to the child process through environment variables and are not saved by the helper. They still need protection while the process is running. If you do not use temporary credentials, press Enter at the Security Token prompt. A temporary credential must remain valid until completion.

The inventory credential needs to query IAM domains, projects and regions, Config/RMS resources, the catalog list APIs, OBS buckets and content, and billing/subscription data. Deletion also needs the specific actions of each service. The operation map in docs/PERMISSOES_E_OPERACOES.md helps review this scope, but it is not a ready IAM policy: an SDK operation name and an IAM action are different concepts.

A 401/403 denial, a missing endpoint or a resource hidden by authorization must be treated as an unverified query. The script does not widen permissions, does not disable MFA and does not bypass deletion protection or retention. The scope is what the credential can query; discovery does not prove access to the entire account.

For a custom project, merge this format into config.json, using the real values returned by IAM:

```json
{
  "extra_projects": [
    {"project_id": "REAL_PROJECT_ID", "region": "sa-brazil-1"}
  ]
}
```

This snippet does not replace the full file. Changing configuration, catalog or account requires generating a new plan.

## 7. First test on the account: inventory only

Stop pipelines and external tools that create resources or write to buckets. Check that the account is the correct PoC. The following command queries the cloud and writes local files; it sends no deletion or cancellation:

```bash
python tools/cloud_session.py plan --config config.json --plan plan.json --lang en
```

Type Account ID, AK and SK in the terminal. The helper asks for this information again in each session; it keeps no credential file.

The inventory queries each adapter in each project and paginates the results. Large buckets may require many listings. A long time may pass without a new line in the terminal. The total time may exceed the timeout of a single phase, because there are many APIs, pages, regions and phases.

After completion, read the plan:

```bash
python tools/review_report.py plan.json
```

| Plan or report field | What to check |
| --- | --- |
| domain_id and scopes | Expected account, projects and regions |
| resources | Every ID and action you accept to execute |
| errors and checks | Unconfirmed queries, including services with no apparent use |
| bucket stats | Versions, delete markers, bytes of the versions and incomplete multipart uploads |
| billing.subscriptions | Contracted products and the chosen handling |
| reconciliation | Config/billing IDs that were not reconciled |
| known_coverage_gaps | Services/types that need specific review |

Do not edit plan.json to remove targets. The hash must reject edits. This version does not allow testing just one VM inside a shared account. For a small destructive test, use an entirely disposable PoC account that already contains only the test resources.

## 8. Integrated deletion on the disposable account

Deletion of data and resources is permanent. The integrated test must have its expected set documented before execution, including data, disks, backups, network, logs and buckets. The engine does not create new backups automatically.

Confirm that the plan was generated with the same configuration, is within its validity and contains no unverified queries. Check also the gaps outside the catalog. The recommended path is the guided teardown (section 18). To run deletion step by step, record the execution acceptance (section 17) and then run, replacing YOUR_ACCOUNT_ID with the real identifier, without angle brackets:

```bash
python tools/acceptance.py accept --kind execution --plan plan.json
python tools/cloud_session.py apply --config config.json --plan plan.json --confirm-domain YOUR_ACCOUNT_ID --acknowledge-data-loss
```

Each line above is a single command, even if it appears wrapped in the document. The helper requires both destructive arguments and a valid execution acceptance for the same account and plan before asking for credentials, and compares the typed Account ID with the argument. The engine repeats its own identity and plan validations.

Before deletions, the engine checks the AS/CCE controllers. A new controller or an unconfirmed query stops execution. Yearly/monthly CCE receives the cascade preset before an eventual BSS cancellation. Groups and clusters must disappear before the dependent phases.

An accepted API response is not enough. The delete_requested event means the request was sent; absence_confirmed means that the subsequent direct listing did not find the planned target. Failures in other phases may allow the remaining targets to continue and stay in the report. A failure in the controller phase stops the sequence.

If the process is interrupted, deletions already performed are not undone. There is no data rollback. Check ongoing operations, run audit and generate a new plan for what remains. Do not repeatedly trigger the same apply while a deletion or cancellation is in progress.

The --allow-incomplete-inventory option exists for a deliberate partial teardown. It is not recommended for the first test and does not make coverage complete. It also does not skip the current check of the AS/CCE controllers.

## 9. OBS and subscription scenarios

### OBS

The engine tries to abort pending multipart uploads, delete current and historical versions and remove delete markers before deleting the bucket. It then checks the account's bucket list. The cleanup does not download or restore objects to remove them. The empty-bucket requirement is described in the [OBS documentation](https://support.huaweicloud.com/intl/en-us/sdk-python-devg-obs/obs_22_0804.html).

For an integrated test, choose a disposable bucket of the account itself that already has objects. If there is versioning and incomplete uploads, check the counters in the plan and verify removal after apply. The local suite already exercises 1,200 versions, 7 delete markers and 1,005 multipart uploads with simulated responses.

The scope of the planned bucket includes all content at apply time, including objects written after plan. New buckets are left for another plan. WORM, retention, legal hold or protection may prevent deletion and must appear as pending items. These blocks are not bypassed.

### Subscriptions

| Mode in config.json | Effect on subscriptions during apply |
| --- | --- |
| report | Only records contracts; does not cancel them |
| disable_auto_renew | Requests cancellation of auto-renewal |
| unsubscribe | Requests eligible full cancellation, including current usage and renewal |

The unsubscribe mode may release resources and data and is subject to the product's refund, fee and eligibility rules. Test it only when contractual cancellation is also part of the goal. To select the full example, copy config.unsubscribe.example.json over config.json before generating a new plan.

The returned order_id proves a request, not completion of the cancellation nor a guaranteed refund. Check the order in the Billing Center. The action on main resources may affect associated children according to BSS. Ineligible products or those with a pending transaction remain as failures/review.

## 10. Audit, exit codes and acceptance criteria

After the deletion:

```bash
python tools/cloud_session.py audit --config config.json --lang en
```

Open the report.json in the run folder indicated in the finished event. To summarize a real report, give the exact path of that file to tools/review_report.py.

| Code | How to interpret |
| --- | --- |
| 0 for plan | Plan generated without query failures. It may contain active resources |
| 0 for apply/audit | The implemented queries found no listed pending items; not a universal certification |
| 1 from the engine | Fatal error, for example invalid configuration, identity or plan |
| 2 from the engine | Queries, resources, subscriptions, reconciliation or execution with pending items |
| 2 from the helper | May also mean invalid usage or missing execution acceptance, before reaching the cloud |

In PowerShell, check $LASTEXITCODE right after the command. In Bash, check echo $? before running another command.

Consider the local test approved when 65 tests pass, selfcheck=0 and integrity is valid before local changes. Consider the integrated test technically finished when each expected target has confirmed absence or a justified pending item, without confusing pending items with approval of a full cleanup.

To close the PoC account with respect to cost, also review services outside the catalog, contracts and consumption by period in the Billing Center. Config may update with delay; the billing reconciliation includes the current and previous months and may contain historical records. This review must distinguish late postings from new consumption.

Stopping ECS may keep costs of disks, IPs and bandwidth; see the [ECS billing termination documentation](https://support.huaweicloud.com/intl/en-us/price-ecs/ecs_billing_9000.html). Deleting OBS also does not remove earlier usage or minimum storage conditions described in the [OBS storage billing](https://support.huaweicloud.com/intl/en-us/price-obs/obs_42_0003.html).

## 11. Evidence produced

| Path | Content |
| --- | --- |
| plan.json | Real plan generated by you, with integrity and validity |
| reports/offline_<date>/local_validation.json | Summary of the local tests |
| reports/offline_<date>/local_validation.log | Detailed output of tests and selfcheck |
| reports/<date>/report.json | Inventory, unverified queries, reconciliation and failures |
| reports/<date>/coverage.json | Catalog and gaps of the running version |
| reports/<date>/events.jsonl | One JSON line per operational event |
| reports/schedule_events.jsonl | Alerts sent or failed and teardown marked as completed |
| reports/acceptance_delivery.jsonl | Delivery status of each acceptance receipt |
| acceptances/*.json and *.md | Acceptance receipts (schedule and execution) |
| docs/TEST_CHECKLIST.en.csv | Manual record of result, evidence and status per scenario |

There is no real report of your account inside the kit: the only distributed reports are fictitious examples and evidence of local tests. Real reports and acceptance receipts may contain Account ID, Resource IDs, names, regions and personal data (name, e-mail). Review these data before sharing and never add AK/SK, Security Token or the SMTP password to the evidence.

## 12. Diagnosis and recovery

| Symptom | Action |
| --- | --- |
| ModuleNotFoundError | Install requirements.txt with the same Python used to run |
| passed=false in integrity | Compare the indicated file with the original package; config.json, schedule.json, acceptances/ and secrets/ are not part of the manifest |
| No hidden password input | Use a local interactive terminal; do not type secrets in a literal command |
| Account ID different/not authorized | Check account, credential and the difference between Account ID and Project ID |
| HTTP 401/403 or expired token | Fix authorization/validity and generate another plan; do not treat it as a missing resource |
| Unmapped region | Fix extra_projects using the project returned by IAM |
| Endpoint/service not available | Check the region coverage and the official endpoint; do not invent a hostname |
| Plan expired/changed | Generate another plan without editing the existing JSON |
| New or unverifiable controller | Redo the inventory and fix access before deleting dependencies |
| Deletion timeout | Check the job in the service; audit before deciding on a new attempt |
| Partial OBS failure | Check WORM, retention, permissions and remaining content |
| BSS cancellation refused | Check contract, eligibility and ongoing transactions |
| Code 2 with everything apparently deleted | Examine errors, RMS, billing.subscriptions, historical reconciliation and recorded failures |
| apply refused for missing acceptance | Record the execution acceptance for the current plan (menu step 12/13 or acceptance.py accept --kind execution) |
| Alert e-mail not received | Check reports/schedule_events.jsonl, run poc_schedule.py test-email and check host, port, security, sender and password |
| Time zone not found (Windows) | Install requirements.txt again (tzdata package) |

If you change code, catalog or configuration, run the relevant tests and generate a new plan. Changes to the distributed files also change their hashes: keep the original ZIP to compare with the modified copy.

## 13. Coverage limits that need review

The coverage.csv matrix is the reference of implemented operations. Do not read the name of a product in the matrix as support for all its subtypes and commercial modalities.

There are known gaps for CCI/CCE Autopilot; BMS/DeH/DSS; SFS outside the covered types; GaussDB NoSQL and certain backup families; recycle bins and cross-region copies; additional ModelArts APIs; DLI, DRS, DataArts, MRS, ROMA, APIG and other data services; VPN, Direct Connect, Cloud Connect and global networking; ER attachments other than VPC; WAF, DBSS, DEW and additional security products; Marketplace, support, reservations and packages.

HSS quotas are queried for audit; external hosts do not have their protection disabled by this script. Deleting a SecMaster workspace does not automatically cancel a license. IAM controls, credentials and the account itself are kept. Deletion protection and immutable retention may leave resources pending.

The correct conclusion of this version is about the queries and actions performed. For full coverage of the concrete account, reconcile the inventory, the permissions and the services outside the catalog before stating that there will be no new consumption.

## 14. Package references

README.en.md contains the technical details and the official references for ECS, OBS, Config, CCE, ELB, databases, HSS and Billing Center. The catalog was checked against the models of the [official Huawei Cloud Python SDKs](https://github.com/huaweicloud/huaweicloud-sdk-python-v3).

This manual was prepared from the distributed code and the local checks. The test evidence does not include access to your Huawei Cloud account. No real deletion or contract cancellation was executed while the kit was prepared.

## 15. MaaS: query and official examples

docs/MAAS_REFERENCE.en.md describes five official APIs: query, deactivation and deletion of endpoints, plus query and deletion of keys. The Postman collection is in postman/. The examples use IAM authentication and the published REST contracts, without inference calls.

The endpoint operation pages consulted restrict support to CN-Hong Kong. MaaS is not integrated into the engine's apply: the mere presence of the ModelArts adapters does not show cleanup of MaaS. See the documentary validation report and the real inventory before concluding the PoC teardown.

The engine version is 1.1.0; generate new plans with this version. No MaaS call was sent during preparation.

## 16. Teardown schedule and e-mail alerts

### Description

The schedule records the PoC teardown date and sends e-mail notices to the customer, the partner and the support team. Example: a 30-day PoC with teardown on 2027-01-03 and an alert 3 days before, on 2026-12-31. The scheduler does not delete resources: deletion requires credentials, which the kit does not store, and is done by a responsible person in menu step 13.

### Prerequisites

- SMTP server with TLS (STARTTLS on port 587 or SSL on port 465) and, if login is required, an app password.
- E-mails of at least one customer contact and one partner or support contact.
- A machine that stays on at the configured daily time. If it is off, the pending notice is sent on the next run or when the menu is opened.

### Procedure

1. In the menu, run step 6 and provide language, time zone, company, Account ID, PoC start, teardown date, alert days, reminder after the date, daily time, recipients and SMTP data.
2. If SMTP requires login, type the password. It is written only to `secrets/smtp_password` (0600 permissions), or it can be provided by the `POC_SMTP_PASSWORD` variable.
3. At the end, the menu offers the acceptance statement (section 17).
4. Run step 8, option 3, to send a test e-mail, and option 4 to see the content of the next alert without sending it.
5. Run step 8, option 1, to install the daily task (crontab on Linux/macOS, Task Scheduler on Windows).

### Expected result

| Date (example) | Notice |
| --- | --- |
| Until 2026-12-30 | None |
| 2026-12-31 | Alert "Teardown in 3 day(s)" |
| 2027-01-03 | "Teardown scheduled for TODAY" |
| From 2027-01-04 on | "OVERDUE", every `overdue_reminder_days` days, until marked as completed |

Each notice is sent only once. A send failure is recorded in `reports/schedule_events.jsonl` and retried on the next run. To check without waiting for the date:

```bash
python tools/poc_schedule.py tick --dry-run --today 2026-12-31
python tools/poc_schedule.py status
```

After the teardown, mark it as completed in step 9 or at the end of step 13, and remove the daily task in step 8, option 2.

## 17. Acceptance statement (disclaimer)

### Description

The statement is in `docs/DISCLAIMER.en.md` and `docs/DISCLAIMER.pt-BR.md`. It is a template: review it with the partner's legal team before using it with customers. The menu shows a notice when it opens and offers the full statement when no acceptance is recorded for the schedule.

| Type | When | Validity |
| --- | --- | --- |
| Schedule acceptance (`setup`) | Step 6 or 7 | For the Account ID and the scheduled date. Changing the date requires a new acceptance |
| Execution acceptance (`execution`) | Steps 12 and 13, right before deletion | For the exact hash of `plan.json`, for 24 hours |

### Procedure and expected result

1. Read the displayed statement and the context (company, account, dates, subscription mode and, at execution, the plan).
2. Provide name, e-mail, role, company and Account ID and type `I ACCEPT` (in Portuguese, `EU ACEITO`). Any other phrase cancels without recording.
3. Check the files `acceptances/aceite_<type>_<account>_<date>.json` and `.md`.
4. Check the e-mail sent to the partner and support, with the customer and the person who accepted in copy, with both files attached.

The record contains UTC date/time, computer, operating-system user, kit version, hash of the displayed statement and `record_sha256`. `python tools/acceptance.py verify FILE.json` detects changes; the hash is not a digital signature. If the e-mail fails, resend it with `python tools/acceptance.py send FILE.json` or forward the files manually.

Without a valid execution acceptance for the same account and plan, `tools/cloud_session.py apply` refuses execution before asking for credentials.

## 18. Guided teardown on the scheduled date

Step 13 (or `python tools/cloud_session.py guided --lang en`) asks for Account ID, AK and SK only once and runs, in the same session: read-only plan, summary for review, confirmation of a partial teardown if there are unverified queries, confirmation of running early if the date has not arrived, execution acceptance, apply and audit. At the end, it asks whether the schedule should be marked as completed, which stops the reminders. Credentials are not stored.
