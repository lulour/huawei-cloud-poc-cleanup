# PoC teardown — Huawei Cloud public

Version 1.1.0 • Prepared on 2026-12-03 • Python 3.10+ • Dedicated PoC account, international site with `myhuaweicloud.com` endpoints. Portuguese version: `README.md`.

The package provides an executable script to inventory and delete PoC resources, empty and delete OBS buckets and audit pending items. There are **50 service inventory adapters, 49 of them with an automatic action**, plus specific handling for OBS and Billing Center subscriptions. The exact matrix is in `coverage.csv`.

**This version does not universally cover every Huawei Cloud product/resource type and does not certify zero cost.** To address an entire concrete account, run the inventory, check the services present and resolve the pending items and gaps reported. Promising full coverage without inventorying the account would be incorrect. Available APIs, permissions, versions and retention vary between regions.

## Interactive menu (recommended)

```bash
python menu.py --lang en    # menu with the 16 steps and the status of each one
python menu.py --list       # only lists the steps and recorded status
python menu.py --run 1,3-4  # runs non-interactive steps without opening the menu
```

The language can also be set with the `POC_LANG=en` environment variable or switched inside the menu with `i`. The schedule language defines the language of e-mails and of the acceptance statement.

| Step | What it does | Cloud |
| --- | --- | --- |
| 1–4 | Integrity, dependencies, local tests and fictitious report | No |
| 5 | Creates `config.json` and defines subscription handling | No |
| 6 | **Schedules the teardown**: dates, alerts, recipients and SMTP (`schedule.json`) | No |
| 7 | **Shows the statement (disclaimer) and records the schedule acceptance** | No |
| 8 | Installs/removes the daily OS scheduler, sends a test e-mail or simulates the next alert | No |
| 9 | Schedule status, sending of pending notices and marking as completed | No |
| 10–11 | Generates and reviews the plan (read-only) | Yes |
| 12 | Manual deletion: new execution acceptance + apply | Yes, destructive |
| 13 | **Guided teardown**: plan → review → execution acceptance → apply → audit, with credentials typed once | Yes, destructive |
| 14–16 | Audit, summary of the latest report and MaaS Postman guard test | 14: yes |

The menu orchestrates the helpers (`tools/*.py` and `cleanup.py`), never asks for or stores AK/SK (that remains with `tools/cloud_session.py`) and records step status in `reports/menu_state.json`. When it opens, it shows the permanent-deletion notice, offers the acceptance statement if there is no acceptance for the schedule yet, and sends pending notices if the machine was off at the scheduler time. Cloud and deletion steps only run in interactive mode.

## Teardown schedule and alerts

The schedule defines the PoC teardown date and when to warn. Example: a 30-day PoC with teardown on **2027-01-03** and an alert **3 days before**, on **2026-12-31**.

| Moment | What happens |
| --- | --- |
| Date − N days (`alert_days_before`, e.g. `[3]` or `[7, 3, 1]`) | Alert e-mail to customer, partner and support |
| Scheduled date | "Teardown scheduled for TODAY" e-mail with step 13 instructions |
| After the date | Reminder every `overdue_reminder_days` days until the teardown is marked as completed |

How it works:

1. Step 6 writes `schedule.json` (template: `schedule.example.json`). The SMTP password is not stored in it: the kit reads it from `POC_SMTP_PASSWORD` or `secrets/smtp_password` (0600 permissions), which the scheduler needs to send unattended. Prefer an app password.
2. Step 8 installs a daily task on the computer itself (crontab on Linux/macOS, Task Scheduler on Windows) that runs `python tools/poc_schedule.py tick` at `notify_time`. Each run sends at most one notice and never repeats a notice already sent. A failed send is retried on the next run.
3. **Deletion is not automatic.** It requires cloud credentials, which the kit does not store. On the scheduled date, a responsible person runs step 13. The scheduler only handles dates and e-mails.

The machine must be on at that time. If it is off, the next run, or opening the menu, sends only the most relevant notice (for example, after the date, only the overdue one). Useful commands:

```bash
python tools/poc_schedule.py status                    # phase, days left, pending notice
python tools/poc_schedule.py tick --dry-run --today 2026-12-31   # simulates the notice for a date
python tools/poc_schedule.py test-email                # sends a test e-mail
python tools/poc_schedule.py complete                  # marks as completed and stops the alerts
python tools/poc_schedule.py uninstall                 # removes the daily task
```

## Acceptance statement (disclaimer)

The text is in `docs/DISCLAIMER.en.md` and `docs/DISCLAIMER.pt-BR.md`. **It is a template and must be reviewed by the partner's legal team before use with customers.** There are two acceptances:

| Acceptance | When | Bound to |
| --- | --- | --- |
| `setup` | When scheduling (step 6/7) | Account ID and scheduled date. Changing the date requires a new acceptance |
| `execution` | Before each deletion (steps 12/13) | Exact hash of `plan.json`, valid for 24 h |

The acceptance requires name, e-mail, role, company, Account ID and the phrase `I ACCEPT` (or `EU ACEITO` in Portuguese). The receipt is saved in `acceptances/` as JSON and Markdown, with UTC date/time, computer, operating-system user, kit version, hash of the displayed text and `record_sha256`. It is e-mailed to the partner and support, with the customer and the person who accepted in copy. The hash detects accidental changes; **it is not a digital signature**. If the e-mail fails, the files remain saved for manual forwarding or for `python tools/acceptance.py send FILE.json`.

`tools/cloud_session.py apply` refuses deletion without a valid execution acceptance for the same account and plan. Running `cleanup.py apply` directly is still possible for advanced use but does not go through this control; the supported flow is the menu or `cloud_session.py`.

## How to run

Extract the ZIP and open a terminal inside the `huawei_poc_cleanup` folder. Run it on a machine that will stay available during the whole teardown and has HTTPS access to the public Huawei Cloud endpoints. Execution can take a long time: every service is queried in every project, with pagination and waiting for asynchronous operations. Do not run it inside an ECS of the account that will be deleted.

### 1. Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python cleanup.py selfcheck
```

On Windows, use Python 3.10+ and activate the environment with `.venv\Scripts\Activate.ps1`. The following Python commands are the same.

`selfcheck` checks operations, request models, lists and identifiers against the installed SDKs. It does not access the account. The tested versions are pinned in `requirements.txt`.

### 2. Choose subscription handling

| Example file | Behavior during `apply` |
| --- | --- |
| `config.example.json` | Deletes technical targets; only lists subscriptions. |
| `config.unsubscribe.example.json` | Also requests full cancellation of eligible subscriptions, including the current period and future renewals. |

Keep `report` for the first test (see `START_HERE.md`). Only when the goal is to decommission the PoC account, including subscriptions that may renew, and after reviewing a plan in `report` mode:

```bash
cp config.unsubscribe.example.json config.json
```

**`unsubscribe` is a destructive contractual cancellation.** It may release instances and data, affect discounts and trigger refund/fee conditions according to product rules. The plan records this choice; it is only applied by the `apply` command. If you only need to cancel auto-renewal, set `"subscription_action": "disable_auto_renew"`. Disabling renewal neither deletes the resource nor ends the period already contracted.

### 3. Local credentials

The `Account ID` identifies the **account/domain**, not the `Project ID`. Provide the Account ID in `HUAWEICLOUD_DOMAIN_ID` or in the `domain_id` field of the configuration file.

In Bash, these prompts avoid writing AK/SK as literal values into the history:

```bash
read -r -p "PoC Account ID: " HUAWEICLOUD_DOMAIN_ID
export HUAWEICLOUD_DOMAIN_ID
read -rs -p "Access Key: " CLOUD_SDK_AK
export CLOUD_SDK_AK
read -rs -p "Secret Key: " CLOUD_SDK_SK
export CLOUD_SDK_SK
```

For temporary credentials, also set `CLOUD_SDK_SECURITY_TOKEN`. Never put credentials in code, in the plan or in messages. The key must remain valid until the end of the run; expiration produces pending items, never confirmation of removal.

Required permissions: read IAM domains/regions/projects; list in Config/RMS; the list and specific actions of each adapter in `coverage.csv`; OBS operations to list buckets/objects/versions/multipart uploads, abort uploads, delete versions/objects and delete buckets; read billing and subscriptions. For `unsubscribe`, also the subscription-cancellation permission; for `disable_auto_renew`, renewal cancellation. Regional authorizations must cover the PoC projects. The script does not change IAM policies nor try to bypass denials, MFA, retention or deletion protection.

### 4. Inventory and simulation

Stop pipelines, integrations and external tools that create resources or write data. The script removes AS/CCE covered by the catalog, but it cannot stop an external pipeline from creating new resources during the run.

```bash
python cleanup.py plan --config config.json --plan plan.json
```

Without a subcommand, the behavior is also `plan`. This command **does not change cloud resources**, even when `subscription_action` is `unsubscribe`. It writes:

- `plan.json`: account, projects, targets, OBS summary data, subscription mode and query failures;
- `reports/<run>/report.json`: inventory and reconciliation with Config and billing;
- `reports/<run>/coverage.json`: catalog and known gaps;
- `reports/<run>/events.jsonl`: events without AK/SK or full response bodies.

Check especially `errors`, `resources`, `billing.subscriptions`, `reconciliation` and `known_coverage_gaps`. Missing permission or an unavailable service is not the same as an empty list. Endpoints unknown to the SDK also remain as unverified queries. Fix access and, when applicable, use the officially published endpoint in `endpoint_overrides`, for example the key `"ecs:sa-brazil-1"`; do not invent the hostname.

Discovery uses the projects visible in IAM and maps their names to regions. Custom projects without an identifiable region appear as `iam.unmapped_project`; map them in `extra_projects`:

```json
{
  "extra_projects": [
    {"project_id": "REAL_ID_RETURNED_BY_IAM", "region": "sa-brazil-1"}
  ]
}
```

This snippet must be merged into the existing configuration file. A mapping does not replace permissions: the ID must have been returned by IAM.

The plan is valid for 24 hours by default. Changes in the catalog, account or configuration require a new plan. The hash detects accidental edits; **it is not a cryptographic signature of authorship**. Protect code, configuration and plan locally against changes.

### 5. Deletion

After reviewing the plan, the supported path is the guided teardown (step 13 of the menu or `python tools/cloud_session.py guided`), or step 12. The engine command, for advanced use, is:

```bash
python cleanup.py apply \
  --config config.json \
  --plan plan.json \
  --confirm-domain "$HUAWEICLOUD_DOMAIN_ID" \
  --acknowledge-data-loss
```

**Deletion of databases, disks, backups, logs and OBS data is permanent.** No new backups are created automatically, because they could also generate charges. Before deleting, preserve outside the account only the data you decide to keep.

By default, unverified queries in the plan prevent execution. If a partial teardown is deliberately useful, there is `--allow-incomplete-inventory`; it does not turn failures into success and does not skip the current check of AS/CCE controllers. A controller that cannot be verified or is new since the plan stops execution before the other deletions. Do not use this option to conclude that the account was entirely cleaned.

The script restricts direct deletions to the IDs in the plan. API cascades may delete child/associated resources. In OBS, it authorizes emptying all content of the planned buckets at `apply` time, including objects/versions added after the plan. New buckets are left for another plan. No object is downloaded/restored in order to delete it.

### 6. Audit after execution

```bash
python cleanup.py audit --config config.json
```

The audit is read-only. For new or remaining targets, fix the cause, generate another plan and run again. Do not run two concurrent teardowns on the same account. A request accepted by the API is not confirmation of completion: the script queries the services again and records operations that did not disappear before the timeout.

| Exit code | Meaning |
| --- | --- |
| `0` for `plan` | Plan generated without query failures; it may contain active resources. |
| `0` for `apply`/`audit` | The implemented queries found no listed resources/technical pending items. Does not certify universal coverage or absence of charges. |
| `1` | Fatal configuration, account, plan or startup error. |
| `2` | Unverified queries, resources, subscriptions or pending execution failures. |

Config may take time to reflect deletions. The billing data queried includes the current and previous months, so it also contains historical usage. Unreconciled IDs are leads for investigation, not proof of current consumption. Unreconciled billing records also keep exit code `2`, even when they may be historical. Check the **consumption period** and the Resource ID in the Billing Center; charges posted after deletion may correspond to earlier usage.

## Coverage and execution sequence

| Group | Implemented handling |
| --- | --- |
| IAM | Validates the account and discovers projects/regions. Keeps users, keys, agencies and the account. |
| AS / CCE | Deletes groups and clusters; waits for controllers to disappear before the other phases. CCE requests cascade deletion of volumes, network and logs. For yearly/monthly CCE, presets the parameters before requesting BSS cancellation. |
| ECS | Deletes VMs and requests deletion of associated volumes and IPs; EVS/EIP have their own sweep. |
| Databases | RDS, GaussDB for MySQL, GaussDB/openGauss, DDS, DWS and DDM through specific adapters. Runs no SQL. |
| Cache / messaging / search | DCS, Kafka, RabbitMQ, RocketMQ and CSS. |
| ModelArts | Notebooks, new-API training, services in the inference list and pools. Requests a stop when applicable, then deletion. |
| Persistent data | CBR backups/vaults, EVS/DWS snapshots, EVS volumes, SFS Turbo, private images and manual backups explicitly listed in the catalog. RDS queries backups per instance before the database deletion phase. |
| Network | Public NAT and SNAT/DNAT rules, ELB with cascade, VPC endpoints, ER and VPC attachments, EIP and shared bandwidth, subnets, security groups and VPCs. Uncovered dependencies may block deletion. |
| Security | Tries to delete CFW instances and SecMaster workspaces. Queries HSS quotas for audit. Deleting a workspace does not by itself cancel a SecMaster license. |
| Logs and others | LTS streams/groups, FunctionGraph, SMN topics and public/private DNS zones. |
| OBS | Lists the account's buckets in all returned regions; removes incomplete multipart uploads, current and old versions and delete markers; deletes the buckets and checks the list again. |
| Subscriptions | Queries international BSS; depending on configuration, only reports, cancels renewal or requests full cancellation of eligible main resources. Children follow the relations defined in BSS. |
| Cross audit | Config/RMS + billing records of the current/previous month + subscription list. |

The catalog does not filter only resources with `ACTIVE` status: stopped and unattached resources and backups may also cost. It does not include every subtype of the products listed. The exact list of calls and filters prevails over the summary above.

CCE uses `delete_obs=false`: buckets are emptied by the OBS handling, which confirms the owner. This avoids using a Kubernetes volume reference to wipe a bucket of another account. Removal of other children by CCE/ELB follows the service API and may reach resources that were not an independent line in the plan.

### Items that still require specific review

- CCI, CCE Autopilot, BMS, DeH, DSS and classic SFS/SFS 3.0 outside CCE.
- GaussDB NoSQL, GaussDB MySQL backups, RDS backups of already-deleted instances, recycle bins and cross-region copies.
- Legacy jobs, workflows, hyperclusters and additional ModelArts inference APIs.
- DLI, DRS, DataArts, MRS, ROMA, APIG, DIS, SWR, SMS and AOM.
- VPN, Direct Connect, Cloud Connect, global EIP, global accelerator and ER attachment types other than VPC.
- WAF, DBSS, DEW, additional security subscriptions/features, Marketplace services, support, reservations, savings plans and packages.
- Backups/vaults with immutable retention, OBS with WORM/legal hold, parallel file systems and resources under deletion protection.
- Services not integrated with Config, outside the catalog, in another site or hidden by IAM permissions.
- Not yet confirmed against the official documentation (review before a real apply): whether the `default` security group can be deleted; whether the IMS `owner` filter expects the Account ID or the Project ID; and whether resources intentionally kept (IAM, default KMS keys) prevent `audit` from returning 0.

These items are not universally removed by this version. `coverage.json` also tracks them. An empty Config inventory does not prove the whole account is empty.

## Billing specifics

**Stopping ECS is not enough.** EVS, EIP, bandwidth and certain instance types may keep charging. That is why the goal here is to decommission and delete.

**OBS:** a bucket can only be deleted when there are no objects, versions, delete markers or incomplete uploads. WORM/retention may prevent deletion. In classes with a minimum storage duration, deleting early does not remove the charge for the minimum period: Infrequent Access 30 days, Archive 90 days and Deep Archive 180 days, depending on product/region. Requests and earlier usage may also be billed.

**HSS:** the documentation states that deleting an ECS/CCE node releases the pay-per-use HSS quota and ends its billing; a yearly/monthly quota stays idle and needs cancellation. External hosts, WTP and additional services require their own review. The script does not automatically disable protection of hosts outside the account.

**Subscriptions:** not every product supports cancellation by API. Resources with an ongoing transaction, commercial conditions or contracted through another site may require specific support. Failures stay in the report. An `order_id` means a cancellation request, not settlement nor guaranteed refund. Cancelling auto-renewal alone does not prove absence of consumption after expiry.

## Tests and maintenance

```bash
python -m unittest discover -s tests -v
python cleanup.py selfcheck
python tools/check_local.py      # both, with network blocked: 65 tests expected
```

The tests use simulated APIs and a simulated SMTP server. They check pagination, account identification, execution guard, plan integrity, periodic CCE cascade before cancellation, waiting for asynchronous deletion, new IDs, query failures, OBS cleanup with more than a thousand entries, alert dates, catch-up after the machine was off, retry after a failed e-mail, acceptance records and the refusal of `apply` without acceptance. **There was no integrated test or deletion of resources in a real Huawei Cloud account.**

To extend coverage, add explicit adapters in `catalog.py` using official SDK operations, validate parameters and dependencies in the documentation, run the tests and `selfcheck` and generate a new plan. Never derive a DELETE automatically from the name of an RMS resource: IDs, scopes, contracts and dependencies differ between services.

## Official references

- Huawei Cloud Python SDK: https://github.com/huaweicloud/huaweicloud-sdk-python-v3
- ECS billing termination: https://support.huaweicloud.com/intl/en-us/price-ecs/ecs_billing_9000.html
- OBS bucket deletion and empty requirement: https://support.huaweicloud.com/intl/en-us/sdk-python-devg-obs/obs_22_0804.html
- OBS classes and minimum storage duration: https://support.huaweicloud.com/intl/en-us/price-obs/obs_42_0003.html
- OBS WORM: https://support.huaweicloud.com/intl/en-us/usermanual-obs/obs_03_0718.html
- Account inventory in Config: https://support.huaweicloud.com/intl/en-us/api-rms/rms_04_0104.html
- Config inventory limits: https://support.huaweicloud.com/intl/en-us/rms_faq/rms_08_0800.html
- CCE deletion: https://support.huaweicloud.com/intl/en-us/api-cce/cce_02_0241.html
- ELB cascade deletion: https://support.huaweicloud.com/intl/en-us/api-elb/DeleteLoadBalancerCascade.html
- RDS backups per instance: https://support.huaweicloud.com/intl/en-us/api-rds/rds_09_0005.html
- DDS backups: https://support.huaweicloud.com/intl/en-us/api-dds/dds_api_0029.html
- HSS quotas after deleting ECS/CCE: https://support.huaweicloud.com/intl/en-us/hss2.0_faq/hss_01_0745.html
- International BSS subscriptions: https://support.huaweicloud.com/intl/zh-cn/api-oce/api_order_00021.html
- BSS subscription cancellation: https://support.huaweicloud.com/api-oce/api_order_00019.html
- Renewal cancellation: https://support.huaweicloud.com/intl/zh-cn/api-bpconsole/api_order_00023.html

## Changes in version 1.1.0

- Teardown schedule with a scheduled date, e-mail alerts (SMTP with TLS) before, on and after the date, and a daily OS task (crontab or Task Scheduler).
- Acceptance statement (disclaimer) shown by the menu, recorded as JSON/Markdown and sent to the partner and support. Execution acceptance bound to the plan and required by `cloud_session.py apply`.
- Guided teardown (`cloud_session.py guided` / step 13) with credentials typed only once.
- Menu, e-mails, acceptance and documentation in Portuguese and English (`README.en.md`, `START_HERE.md`, `docs/*.en.md`).
- New dependency `tzdata` (time zones on Windows). Engine 1.1.0: earlier plans must be generated again.

## Changes in version 1.0.2

Fixes validated against the documentation embedded in the official SDK models (version 3.1.225):

- ECS `ListServersDetails`: `offset` is a page number starting at 1, not a record offset. Version 1.0.1 requested page 100 after the first one and missed servers beyond the 100th. New `page` pagination.
- CSS `ListClustersDetails`: `offset` starts at 1. New `offset_from_1` pagination.
- ModelArts `ListNotebooks` accepts `limit` of 10, 20 or 50 only; Kafka, RabbitMQ and RocketMQ accept at most 50. Version 1.0.1 sent 100, which may leave these queries unverified in every project and block apply. The catalog now declares these limits.
- New `menu.py` and 9 additional tests. The catalog changed: plans from 1.0.1 must be generated again.

## Huawei documentation review and MaaS

Revision 1.0.1 relates the adapters to the models and HTTP metadata of the official SDKs in docs/OPERACOES_SDK_HUAWEI.csv/JSON. There are 102 operation occurrences; the map does not represent integrated tests.

MaaS has official APIs to query, deactivate/delete endpoints and to query/delete API keys. The examples are in postman/ and docs/MAAS_REFERENCE.en.md. They are not integrated into the automatic execution of cleanup.py. The documented endpoint operations indicate support in CN-Hong Kong. An IAM management token is not an inference API key.

See docs/REFERENCIAS_HUAWEI.csv and docs/VALIDACAO_APIS_MAAS.json for sources and validation level. No real call or inference was executed. Plans from version 1.0.0 must be generated again.
