#!/usr/bin/env python3
"""Huawei Cloud Public PoC teardown. Read README before executing apply.
Default command is plan; no cloud writes without apply + account/data-loss flags.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import importlib
import inspect
import json
import os
from pathlib import Path
import re
import sys
import time
from datetime import datetime, timezone
from catalog import CATALOG, BY_KEY, KNOWN_GAPS, serializable

VERSION = "1.0.2"
ROOT = Path(__file__).resolve().parent
MISSING = object()

class CleanupError(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def write_json(path, value):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        os.chmod(tmp, 0o600)
        json.dump(value, f, indent=2, ensure_ascii=False, default=str)
        f.write("\n")
    tmp.replace(p)


def path_get(obj, path, default=MISSING):
    value = obj
    for part in path.split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        else:
            if default is MISSING:
                raise CleanupError(f"Campo ausente na resposta: {path}")
            return default
    return value


def snake(name):
    name = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name).lower()


def render(value, ctx):
    if isinstance(value, str) and value.startswith("$"):
        result = path_get(ctx, value[1:])
        if result is None or result == "":
            raise CleanupError(f"Valor vazio para {value}")
        return result
    if isinstance(value, dict):
        return {k: render(v, ctx) for k, v in value.items()}
    if isinstance(value, list):
        return [render(v, ctx) for v in value]
    return value


def make_model(module, type_name, values):
    """Build public SDK model classes; reject typos instead of silently losing fields."""
    if values is None:
        return None
    if type_name.startswith("list["):
        return [make_model(module, type_name[5:-1], v) for v in values]
    if type_name.startswith("dict(") or type_name in ("str", "int", "bool", "float", "object", "date", "datetime"):
        return values
    cls = getattr(module, type_name)
    if not isinstance(values, dict):
        # SDK enum classes accept serialized strings in request query parameters.
        return values
    fields = cls().openapi_types
    unknown = set(values) - set(fields)
    if unknown:
        raise CleanupError(f"{type_name}: campos desconhecidos: {sorted(unknown)}")
    return cls(**{k: make_model(module, fields[k], v) for k, v in values.items()})


def error_info(exc):
    # Never emit complete HTTP headers, request bodies or exception strings.
    result = {"exception": type(exc).__name__}
    for field in ("status_code", "error_code", "request_id"):
        v = getattr(exc, field, None)
        if v is not None:
            result[field] = str(v)
    if isinstance(exc, CleanupError):
        result["message"] = str(exc)
    return result


def default_config():
    return {"domain_id": "", "iam_endpoint": "https://iam.myhuaweicloud.com",
            "rms_endpoint": "https://rms.myhuaweicloud.com",
            "billing_endpoint": "https://bss-intl.myhuaweicloud.com",
            "obs_endpoint": "https://obs.ap-southeast-1.myhuaweicloud.com",
            "subscription_action": "report", "page_size": 100,
            "phase_timeout_seconds": 900, "poll_seconds": 15,
            "plan_max_age_hours": 24, "extra_projects": [], "endpoint_overrides": {}}


def load_config(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cfg = default_config()
    if set(data) - set(cfg):
        raise CleanupError("Chaves desconhecidas no config: " + str(sorted(set(data) - set(cfg))))
    cfg.update(data)
    domain = os.getenv("HUAWEICLOUD_DOMAIN_ID") or cfg["domain_id"]
    if not re.fullmatch(r"[A-Za-z0-9-]{16,64}", domain or ""):
        raise CleanupError("Defina HUAWEICLOUD_DOMAIN_ID com o Account ID da conta PoC.")
    cfg["domain_id"] = domain
    if cfg["subscription_action"] not in ("report", "disable_auto_renew", "unsubscribe"):
        raise CleanupError("subscription_action deve ser report, disable_auto_renew ou unsubscribe.")
    for k in ("iam_endpoint", "rms_endpoint", "billing_endpoint", "obs_endpoint"):
        if not re.fullmatch(r"https://[a-z0-9.-]+\.myhuaweicloud\.com", cfg[k]):
            raise CleanupError(f"Endpoint público inválido: {k}")
    for endpoint in cfg["endpoint_overrides"].values():
        if not re.fullmatch(r"https://[a-z0-9.-]+\.myhuaweicloud\.com", endpoint):
            raise CleanupError("Override deve ser um endpoint HTTPS público myhuaweicloud.com.")
    if not 1 <= cfg["page_size"] <= 100 or not 1 <= cfg["poll_seconds"] <= 60:
        raise CleanupError("page_size: 1..100; poll_seconds: 1..60.")
    if cfg["phase_timeout_seconds"] < cfg["poll_seconds"] or cfg["plan_max_age_hours"] <= 0:
        raise CleanupError("Timeout/validade do plano inválidos.")
    return cfg


class SDK:
    def __init__(self, cfg):
        self.cfg = cfg
        self.ak = os.environ.get("CLOUD_SDK_AK")
        self.sk = os.environ.get("CLOUD_SDK_SK")
        self.st = os.environ.get("CLOUD_SDK_SECURITY_TOKEN")
        if not self.ak or not self.sk:
            raise CleanupError("Defina CLOUD_SDK_AK e CLOUD_SDK_SK localmente; não os compartilhe.")
        self.clients = {}

    def client(self, service, version, scope=None):
        from huaweicloudsdkcore.auth.credentials import BasicCredentials, GlobalCredentials
        from huaweicloudsdkcore.http.http_config import HttpConfig
        scope = scope or {"region": "global", "project_id": ""}
        key = (service, version, scope["region"], scope["project_id"])
        if key in self.clients:
            return self.clients[key]
        mod = importlib.import_module(f"huaweicloudsdk{service}.{version}")
        classes = [getattr(mod, n) for n in dir(mod) if n.endswith("Client") and not n.endswith("AsyncClient")]
        if len(classes) != 1:
            raise CleanupError(f"SDK client ambíguo: {service}")
        cfg = HttpConfig.get_default_config()
        cfg.timeout = (10, 60)
        cfg.retry_times = 0
        creds = (GlobalCredentials(self.ak, self.sk, self.cfg["domain_id"]) if scope["region"] == "global"
                 else BasicCredentials(self.ak, self.sk, scope["project_id"]))
        if self.st:
            creds = creds.with_security_token(self.st)
        builder = classes[0].new_builder().with_credentials(creds).with_http_config(cfg)
        endpoint = self.cfg["endpoint_overrides"].get(f"{service}:{scope['region']}")
        if scope["region"] == "global":
            endpoint = self.cfg[{"iam": "iam_endpoint", "rms": "rms_endpoint", "bssintl": "billing_endpoint"}[service]]
        if endpoint:
            builder = builder.with_endpoint(endpoint)
        else:
            # SDK metadata is used for every regional endpoint; never guess hostnames.
            regmod = importlib.import_module(f"huaweicloudsdk{service}.{version}.region.{service}_region")
            cls = next(getattr(regmod, n) for n in dir(regmod) if n.endswith("Region") and n != "Region")
            builder = builder.with_region(cls.value_of(scope["region"]))
        client = builder.build()
        self.clients[key] = (mod, client)
        return mod, client

    def call(self, service, version, operation, args, scope=None, read=True):
        mod, client = self.client(service, version, scope)
        req = make_model(mod, operation + "Request", args)
        attempts = 4 if read else 1
        for attempt in range(attempts):
            try:
                response = getattr(client, snake(operation))(req).to_dict()
                if response.get("error_code"):
                    raise CleanupError(f"{service}.{operation}: erro de aplicação {response['error_code']}")
                return response
            except Exception as exc:
                if attempt + 1 >= attempts or getattr(exc, "status_code", 0) not in (429, 500, 502, 503, 504):
                    raise
                time.sleep(min(2 ** attempt, 10))


def read_pages(sdk, service, version, op, items, args=None, scope=None,
               pagination="offset", id_path="id", page_size=100):
    params = copy.deepcopy(args or {})
    seen_pages = set()
    marker = None
    offset = 0
    while True:
        p = copy.deepcopy(params)
        if pagination == "offset": p.update(limit=page_size, offset=offset)
        # ECS ListServersDetails: offset is a 1-based page number (official SDK model).
        elif pagination == "page": p.update(limit=page_size, offset=offset // page_size + 1)
        # CSS ListClustersDetails: offset 1 means "start from the first cluster".
        elif pagination == "offset_from_1": p.update(limit=page_size, offset=offset + 1)
        elif pagination == "body_offset": p.setdefault("body", {}).update(limit=page_size, offset=offset)
        elif pagination == "start_number": p.update(limit=page_size, start_number=offset)
        elif pagination == "iam_page": p.update(per_page=page_size, page=offset // page_size + 1)
        elif pagination == "marker":
            p["limit"] = page_size
            if marker is not None: p["marker"] = str(marker)
        elif pagination == "function_marker":
            p["maxitems"] = str(page_size)
            if marker is not None: p["marker"] = str(marker)
        response = sdk.call(service, version, op, p, scope)
        batch = path_get(response, items)
        if not isinstance(batch, list):
            raise CleanupError(f"{service}.{op}: {items} não é uma lista")
        if batch:
            sig = digest(batch)
            if sig in seen_pages:
                raise CleanupError(f"Paginação repetida: {service}.{op}; inventário incompleto")
            seen_pages.add(sig)
            yield from batch
        if pagination == "none" or not batch:
            return
        if pagination == "function_marker":
            nxt = response.get("next_marker")
            if nxt is None or str(nxt) in ("", "0", "-1"):
                return
        elif pagination == "marker":
            nxt = path_get(response, "page_info.next_marker", None)
            if not nxt:
                if len(batch) < page_size: return
                nxt = path_get(batch[-1], id_path)
        else:
            if len(batch) < page_size: return
            offset += len(batch)
            continue
        if str(nxt) == str(marker):
            raise CleanupError(f"Cursor repetido: {service}.{op}")
        marker = nxt


def adapter_page_size(adapter, requested):
    """Respect per-API page limits documented in the official SDK models."""
    size = requested
    if adapter.max_page_size:
        size = min(size, adapter.max_page_size)
    if adapter.page_size_choices:
        allowed = [v for v in adapter.page_size_choices if v <= size]
        size = max(allowed) if allowed else min(adapter.page_size_choices)
    return size


def discover_scopes(sdk, cfg):
    domains = sdk.call("iam", "v3", "KeystoneListAuthDomains", {})["domains"]
    if cfg["domain_id"] not in {d["id"] for d in domains}:
        raise CleanupError("Account ID não consta entre os domínios autorizados para esta credencial.")
    regs = sdk.call("iam", "v3", "KeystoneListRegions", {})["regions"]
    regions = sorted([r["id"] for r in regs], key=len, reverse=True)
    projects = list(read_pages(sdk, "iam", "v3", "KeystoneListProjects", "projects",
                             {"domain_id": cfg["domain_id"]}, pagination="iam_page"))
    explicit = {p["project_id"]: p for p in cfg["extra_projects"]}
    scopes, unknown = {}, []
    for p in projects:
        if p.get("is_domain") or p.get("name") == "MOS":
            continue
        if p.get("domain_id") and p["domain_id"] != cfg["domain_id"]:
            raise CleanupError("IAM retornou projeto de outro domínio.")
        # Include frozen/disabled projects in coverage accounting; never treat them as empty.
        match = next((r for r in regions if p["name"] == r or p["name"].startswith(r + "_")), None)
        mapped = explicit.get(p["id"])
        region = mapped["region"] if mapped else match
        if not region:
            unknown.append({"project_id": p["id"], "name": p["name"], "reason": "Região não mapeada; configure extra_projects"})
        else:
            scopes[p["id"]] = {"region": region, "project_id": p["id"], "name": p["name"]}
    # Explicit entries must be returned by IAM, not arbitrary destructive scope overrides.
    missing = set(explicit) - {p["id"] for p in projects}
    if missing: raise CleanupError("extra_projects contém projeto não retornado pelo IAM: " + str(sorted(missing)))
    if not scopes: raise CleanupError("Nenhum projeto regional descoberto.")
    return sorted(scopes.values(), key=lambda s: (s["region"], s["project_id"])), unknown


# Only these metadata fields are persisted. SDK responses may contain notebook tokens.
SAFE_FIELDS = ("id", "name", "status", "vpc_id", "nat_gateway_id", "share_type", "billing_mode", "charge_mode", "charging_mode", "resource_id")


def record(adapter, item, scope, parent_id=None):
    rid = path_get(item, adapter.id_path)
    if not isinstance(rid, str) or not rid:
        raise CleanupError(f"{adapter.key}: identificador ausente ou inválido")
    data = {k: item[k] for k in SAFE_FIELDS if k in item and not isinstance(item[k], (dict, list))}
    if adapter.key == "cce.clusters":
        data["billing_mode"] = path_get(item, "spec.billing_mode", None)
    return {"kind": adapter.key, "id": rid, "name": path_get(item, adapter.name_path, rid),
            "scope": scope, "parent_id": parent_id, "data": data,
            "action": "delete" if adapter.delete_op else "manual", "note": adapter.note}


class Scanner:
    def __init__(self, sdk, cfg):
        self.sdk, self.cfg = sdk, cfg

    def adapter(self, adapter, scope, cache=None, parent_ids=None):
        cache = {} if cache is None else cache
        if adapter.key in cache: return cache[adapter.key]
        parents = ([{"id": rid} for rid in sorted(parent_ids)] if parent_ids is not None else
                   self.adapter(BY_KEY[adapter.parent], scope, cache) if adapter.parent else [None])
        records = []
        for parent in parents:
            ctx = {"domain_id": self.cfg["domain_id"], "project_id": scope["project_id"]}
            params = render(adapter.list_args or {}, ctx)
            if parent: params[adapter.parent_arg] = parent["id"]
            items = read_pages(self.sdk, adapter.service, adapter.version, adapter.list_op,
                               adapter.items, params, scope, adapter.pagination,
                               adapter.id_path, adapter_page_size(adapter, self.cfg["page_size"]))
            records.extend(record(adapter, item, scope, parent["id"] if parent else None) for item in items)
        cache[adapter.key] = records
        return records

    def scan(self, scopes):
        resources, errors, checks = [], [], []
        for scope in scopes:
            cache = {}
            for a in CATALOG:
                try:
                    found = self.adapter(a, scope, cache)
                    resources.extend(found)
                    checks.append({"kind": a.key, "scope": scope, "count": len(found), "status": "queried"})
                except Exception as exc:
                    issue = {"kind": a.key, "scope": scope, **error_info(exc)}
                    errors.append(issue)
                    checks.append({**issue, "status": "unverified"})
        return resources, errors, checks


def key(resource):
    return (resource["scope"]["project_id"], resource["kind"], resource.get("parent_id"), resource["id"])


class OBS:
    def __init__(self, sdk, cfg):
        from obs import ObsClient
        self.sdk, self.cfg = sdk, cfg
        self.cls = ObsClient
        self.clients = {}

    def client(self, region=None):
        endpoint = f"https://obs.{region}.myhuaweicloud.com" if region else self.cfg["obs_endpoint"]
        if endpoint not in self.clients:
            self.clients[endpoint] = self.cls(access_key_id=self.sdk.ak, secret_access_key=self.sdk.sk,
                                             security_token=self.sdk.st, server=endpoint,
                                             is_secure=True, ssl_verify=True, timeout=60, max_retry_count=0)
        return self.clients[endpoint]

    @staticmethod
    def check(resp):
        if not 200 <= resp.status < 300:
            raise CleanupError(f"OBS HTTP {resp.status}, code={resp.errorCode}, request_id={resp.requestId}")
        return resp.body

    def buckets(self):
        c = self.client()
        marker, seen = None, set()
        while True:
            body = self.check(c.listBuckets(isQueryLocation=True, maxKeys=1000, marker=marker))
            if not body.owner or body.owner.owner_id != self.cfg["domain_id"]:
                raise CleanupError("OBS bucket owner não corresponde ao Account ID confirmado")
            buckets = body.buckets
            if not isinstance(buckets, list): raise CleanupError("OBS listBuckets sem lista")
            for b in buckets:
                if not b.name or b.name in seen: raise CleanupError("OBS bucket repetido ou sem nome")
                seen.add(b.name)
                region = b.location
                if not region:
                    loc = self.check(c.getBucketLocation(b.name))
                    region = loc.location
                if not re.fullmatch(r"[a-z][a-z0-9-]{2,63}", region or ""):
                    raise CleanupError(f"OBS região inválida do bucket {b.name}")
                yield {"kind": "obs.bucket", "id": b.name, "name": b.name,
                       "scope": {"region": region, "project_id": "global"},
                       "action": "empty_and_delete", "contents_scope": "all_versions_and_uploads_at_apply_time"}
            if not body.isTruncated: return
            nxt = body.nextMarker
            if not nxt or nxt == marker: raise CleanupError("OBS paginação listBuckets inválida")
            marker = nxt

    def stats(self, bucket):
        from obs import Versions, ListMultipartUploadsRequest
        c, name = self.client(bucket["scope"]["region"]), bucket["id"]
        result = {"versions": 0, "delete_markers": 0, "bytes_all_versions": 0, "multipart_uploads": 0}
        km = vm = None
        seen = set()
        while True:
            b = self.check(c.listVersions(name, Versions(max_keys=1000, key_marker=km, version_id_marker=vm)))
            result["versions"] += len(b.versions or [])
            result["delete_markers"] += len(b.markers or [])
            result["bytes_all_versions"] += sum(v.size or 0 for v in b.versions or [])
            if not b.head.isTruncated: break
            nxt = (b.head.nextKeyMarker, b.head.nextVersionIdMarker)
            if not nxt[0] or nxt in seen: raise CleanupError("OBS listVersions paginação inválida")
            seen.add(nxt)
            km, vm = nxt
        km = um = None
        seen = set()
        while True:
            b = self.check(c.listMultipartUploads(name, ListMultipartUploadsRequest(max_uploads=1000, key_marker=km, upload_id_marker=um)))
            result["multipart_uploads"] += len(b.upload or [])
            if not b.isTruncated: break
            nxt = (b.nextKeyMarker, b.nextUploadIdMarker)
            if not nxt[0] or nxt in seen: raise CleanupError("OBS multipart paginação inválida")
            seen.add(nxt)
            km, um = nxt
        return result

    def purge(self, bucket, event):
        from obs import Versions, ListMultipartUploadsRequest, DeleteObjectsRequest, Object
        c, name = self.client(bucket["scope"]["region"]), bucket["id"]
        deadline = time.monotonic() + self.cfg["phase_timeout_seconds"]
        previous = None
        # Drain the FIRST page repeatedly after each successful deletion. This avoids
        # skipping versions when deleting objects changes subsequent page boundaries.
        while True:
            if time.monotonic() > deadline: raise CleanupError(f"OBS timeout multipart: {name}")
            b = self.check(c.listMultipartUploads(name, ListMultipartUploadsRequest(max_uploads=1000)))
            uploads = b.upload or []
            if not uploads:
                if b.isTruncated: raise CleanupError("OBS multipart vazio mas truncado")
                break
            sig = digest([(u.key, u.uploadId) for u in uploads])
            if sig == previous: raise CleanupError("OBS multipart sem progresso")
            previous = sig
            for u in uploads:
                self.check(c.abortMultipartUpload(name, u.key, u.uploadId))
            event("obs_uploads_aborted", bucket=name, count=len(uploads))
        previous = None
        while True:
            if time.monotonic() > deadline: raise CleanupError(f"OBS timeout versões: {name}")
            b = self.check(c.listVersions(name, Versions(max_keys=1000)))
            versions = list(b.versions or []) + list(b.markers or [])
            if not versions:
                if b.head.isTruncated: raise CleanupError("OBS versões vazias mas truncadas")
                break
            objects = []
            for v in versions:
                # OBS uses literal 'null' for the unversioned object's version ID.
                vid = v.versionId if v.versionId is not None else "null"
                objects.append(Object(key=v.key, versionId=vid))
            sig = digest([(v.key, v.versionId) for v in objects])
            if sig == previous: raise CleanupError("OBS versões sem progresso; verifique WORM/retention")
            previous = sig
            for start in range(0, len(objects), 1000):
                batch = objects[start:start+1000]
                resp = self.check(c.deleteObjects(name, DeleteObjectsRequest(quiet=False, objects=batch)))
                if resp.error:
                    raise CleanupError(f"OBS falha parcial deleteObjects: {len(resp.error)} objeto(s)")
                if len(resp.deleted or []) != len(batch):
                    raise CleanupError("OBS deleteObjects não confirmou todos os objetos")
            event("obs_versions_deleted", bucket=name, count=len(objects))
        # Also catches ordinary objects from APIs/storage modes with no listed versions.
        b = self.check(c.listObjects(name, max_keys=1))
        if b.contents or b.is_truncated:
            raise CleanupError("OBS ainda contém objetos; remoção não confirmada")
        self.check(c.deleteBucket(name))
        # Head errors are not treated as absence; verify through the owned bucket list.
        if name in {x["id"] for x in self.buckets()}:
            raise CleanupError("OBS deleteBucket aceito, mas bucket ainda consta na lista")
        event("obs_bucket_absent", bucket=name)

    def close(self):
        for client in self.clients.values(): client.close()


def billing_inventory(sdk, cfg):
    cycles = [datetime.now(timezone.utc).strftime("%Y-%m")]
    # Include previous month so a just-started month does not hide recent services.
    y, m = map(int, cycles[0].split("-"))
    cycles.append(f"{y-1 if m == 1 else y:04d}-{12 if m == 1 else m-1:02d}")
    fees, subscriptions, errors = [], [], []
    for cycle in cycles:
        try:
            fees.extend(read_pages(sdk, "bssintl", "v2", "ListCustomerselfResourceRecords", "fee_records",
                                   {"cycle": cycle}, page_size=cfg["page_size"]))
        except Exception as exc: errors.append({"kind": "billing.fees", "cycle": cycle, **error_info(exc)})
    try:
        subscriptions = list(read_pages(sdk, "bssintl", "v2", "ListPayPerUseCustomerResources", "data",
                                        {"body": {}}, pagination="body_offset", page_size=cfg["page_size"]))
    except Exception as exc: errors.append({"kind": "billing.subscriptions", **error_info(exc)})
    # Only identification/status/amount fields; no entire service resource_info strings.
    allowed = ("resource_id", "parent_resource_id", "resource_name", "region_code", "region", "project_id",
               "service_type_code", "cloud_service_type", "resource_type_code", "resource_type", "status",
               "is_main_resource", "effective_time", "expire_time", "expire_policy", "charge_mode", "amount", "bill_date")
    clean = lambda rows: [{k: r[k] for k in allowed if k in r} for r in rows]
    return {"cycles": cycles, "fees": clean(fees), "subscriptions": clean(subscriptions)}, errors


def build_inventory(sdk, cfg, obs, scopes=None):
    if scopes is None: scopes, unknown = discover_scopes(sdk, cfg)
    else: unknown = []
    resources, errors, checks = Scanner(sdk, cfg).scan(scopes)
    errors.extend({"kind": "iam.unmapped_project", **u} for u in unknown)
    buckets = []
    try:
        buckets = list(obs.buckets())
        for b in buckets:
            try: b["stats"] = obs.stats(b)
            except Exception as exc: errors.append({"kind": "obs.contents", "bucket": b["id"], **error_info(exc)})
    except Exception as exc: errors.append({"kind": "obs.bucket_list", **error_info(exc)})
    resources.extend(buckets)
    rms = []
    try:
        rms = list(read_pages(sdk, "rms", "v1", "ListAllResources", "resources", pagination="marker",
                              page_size=cfg["page_size"]))
        # Persist no service-specific properties. RMS can lag behind direct APIs.
        rms = [{k: r[k] for k in ("id", "name", "provider", "type", "region_id", "project_id") if k in r} for r in rms]
    except Exception as exc: errors.append({"kind": "rms.inventory", **error_info(exc)})
    billing, bill_errors = billing_inventory(sdk, cfg)
    errors.extend(bill_errors)
    return {"created_at": now(), "scopes": scopes, "resources": resources, "errors": errors,
            "checks": checks, "rms": rms, "billing": billing,
            "known_coverage_gaps": KNOWN_GAPS, "zero_cost_certified": False}


def reconciliation(inv):
    ids = {r["id"] for r in inv["resources"]}
    return {"rms_unmatched": [r for r in inv["rms"] if r.get("id") not in ids],
            "billing_unmatched": [r for r in inv["billing"]["fees"] if r.get("resource_id") not in ids],
            "note": "IDs de faturamento/Config não conciliados exigem revisão. Podem representar recursos excluídos, atraso de sincronização ou serviços sem adaptador; não são prova de cobrança atual."}


def validate_plan(plan, cfg):
    if plan.get("version") != VERSION or plan.get("catalog_hash") != digest(serializable()):
        raise CleanupError("Versão/catálogo mudou; gere um novo plano.")
    if plan.get("config_hash") != digest(cfg) or plan.get("domain_id") != cfg["domain_id"]:
        raise CleanupError("Configuração/conta diferente do plano.")
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(plan["created_at"])).total_seconds()
    if age < 0 or age > cfg["plan_max_age_hours"] * 3600:
        raise CleanupError("Plano vencido ou com data futura; gere um novo plano.")
    unsigned = {k: v for k, v in plan.items() if k != "integrity_hash"}
    if plan.get("integrity_hash") != digest(unsigned):
        raise CleanupError("Plano alterado; gere novamente em vez de editar manualmente.")


class Runner:
    def __init__(self, sdk, cfg, obs, event):
        self.sdk, self.cfg, self.obs, self.event = sdk, cfg, obs, event
        self.scanner = Scanner(sdk, cfg)
        self.failures = []

    def subscriptions(self, plan):
        mode = self.cfg["subscription_action"]
        rows = plan["billing"]["subscriptions"]
        # Act only on original main resources, once. Child cascade is defined by BSS.
        mains = {r["resource_id"]: r for r in rows if r.get("is_main_resource") == 1}
        if mode == "report":
            return
        for rid in sorted(mains):
            try:
                if mode == "disable_auto_renew":
                    self.sdk.call("bssintl", "v2", "CancelAutoRenewalResources", {"resource_id": rid}, read=False)
                else:
                    res = self.sdk.call("bssintl", "v2", "CancelResourcesSubscription",
                                        {"body": {"resource_ids": [rid], "unsubscribe_type": 1,
                                                  "unsubscribe_reason_type": 5,
                                                  "unsubscribe_reason": "PoC environment decommission"}}, read=False)
                    if res.get("fail_resource_infos"):
                        raise CleanupError("BSS retornou falha parcial na solicitação de cancelamento")
                    if not res.get("order_ids"):
                        raise CleanupError("BSS não retornou order_ids; cancelamento não confirmado")
                    self.event("unsubscribe_requested", id=rid, order_ids=res["order_ids"])
                self.event("subscription_action_requested", id=rid, action=mode)
            except Exception as exc:
                self.failures.append({"kind": "billing.subscription", "id": rid, **error_info(exc)})

    def phase(self, original):
        pending = {key(r): r for r in original}
        deadline = time.monotonic() + self.cfg["phase_timeout_seconds"]
        latest_errors = {}
        submitted = set()
        pre_attempted = set()
        while pending and time.monotonic() < deadline:
            groups = {}
            for r in pending.values():
                groups.setdefault((r["scope"]["project_id"], r["kind"]), []).append(r)
            for group in groups.values():
                a, scope = BY_KEY[group[0]["kind"]], group[0]["scope"]
                try:
                    parent_ids = {r["parent_id"] for r in group} if a.parent else None
                    live = {key(r): r for r in self.scanner.adapter(a, scope, parent_ids=parent_ids)}
                except Exception as exc:
                    for r in group: latest_errors[key(r)] = error_info(exc)
                    continue
                for old in group:
                    k = key(old)
                    if k not in live:
                        self.event("absence_confirmed", kind=a.key, id=old["id"], scope=scope)
                        pending.pop(k, None)
                        latest_errors.pop(k, None)
                        continue
                    # Successful asynchronous deletion is polled, never resubmitted.
                    if k in submitted: continue
                    current = live[k]
                    ctx = {**current, "domain_id": self.cfg["domain_id"], "project_id": scope["project_id"]}
                    try:
                        if a.pre_delete and k not in pre_attempted:
                            pre_op, pre_args = a.pre_delete
                            try:
                                self.sdk.call(a.service, a.version, pre_op, render(pre_args, ctx), scope, read=False)
                                self.event("stop_requested", kind=a.key, id=current["id"])
                            except Exception as exc:
                                # Already stopped/completed resources may reject Stop;
                                # only verified disappearance can finish the delete.
                                self.event("stop_not_accepted", kind=a.key, id=current["id"], error=error_info(exc))
                            pre_attempted.add(k)
                        args = render(a.delete_args, ctx)
                        response = self.sdk.call(a.service, a.version, a.delete_op, args, scope, read=False)
                        submitted.add(k)
                        self.event("delete_requested", kind=a.key, id=current["id"], scope=scope,
                                   job_id=response.get("job_id"), request_id=response.get("request_id"))
                    except Exception as exc:
                        # Do not treat 404 or a forbidden endpoint as verified absence.
                        latest_errors[k] = error_info(exc)
            if pending: time.sleep(self.cfg["poll_seconds"])
        for k, r in pending.items():
            self.failures.append({"kind": r["kind"], "id": r["id"], "scope": r["scope"],
                                  "reason": "Ausência não confirmada antes do timeout",
                                  **latest_errors.get(k, {})})
        return not pending

    def apply(self, plan):
        # A new/unknown controller could recreate deleted infrastructure. Abort
        # before unsubscribing or deleting any resources if it cannot be checked.
        planned_controllers = {key(r) for r in plan["resources"] if r["kind"] in ("as.groups", "cce.clusters")}
        for scope in plan["scopes"]:
            for name in ("as.groups", "cce.clusters"):
                try:
                    live = self.scanner.adapter(BY_KEY[name], scope)
                    if any(key(r) not in planned_controllers for r in live):
                        raise CleanupError("Controller novo desde o plano; gere um novo plano")
                except Exception as exc:
                    self.failures.append({"kind": name, "scope": scope, **error_info(exc)})
                    self.event("halted", reason="Inventário atual de controllers não confirmado")
                    return
        # Yearly/monthly CCE clusters need cascade parameters preset BEFORE BSS
        # unsubscription. Otherwise service defaults can preserve paid storage.
        if self.cfg["subscription_action"] == "unsubscribe":
            for cluster in plan["resources"]:
                if cluster["kind"] != "cce.clusters" or cluster["data"].get("billing_mode") != 1:
                    continue
                a = BY_KEY["cce.clusters"]
                ctx = {**cluster, "domain_id": self.cfg["domain_id"], "project_id": cluster["scope"]["project_id"]}
                params = render(a.delete_args, ctx)
                params["tobedeleted"] = "true"
                try:
                    self.sdk.call(a.service, a.version, a.delete_op, params, cluster["scope"], read=False)
                    self.event("cce_periodic_cascade_preset", id=cluster["id"])
                except Exception as exc:
                    self.failures.append({"kind": a.key, "id": cluster["id"], **error_info(exc)})
                    self.event("halted", reason="Não foi possível preparar exclusão do CCE periódico")
                    return
        self.subscriptions(plan)
        automatic = [r for r in plan["resources"] if r["kind"] in BY_KEY and BY_KEY[r["kind"]].delete_op]
        for order in sorted({BY_KEY[r["kind"]].order for r in automatic}):
            group = [r for r in automatic if BY_KEY[r["kind"]].order == order]
            self.event("phase_started", order=order, count=len(group))
            ok = self.phase(group)
            if order == 10 and not ok:
                self.event("halted", reason="Controller AS/CCE ainda existe; interrompido para evitar recriação de recursos")
                return
        # OBS is drained last, after sources of logs/data have been removed.
        for bucket in [r for r in plan["resources"] if r["kind"] == "obs.bucket"]:
            try:
                live = {b["id"] for b in self.obs.buckets()}
                if bucket["id"] in live: self.obs.purge(bucket, self.event)
                else: self.event("obs_bucket_absent", bucket=bucket["id"])
            except Exception as exc:
                self.failures.append({"kind": "obs.bucket", "id": bucket["id"], **error_info(exc)})


def selfcheck():
    """Validate all catalog paths/arguments against installed Huawei SDK classes offline."""
    ctx = {"id": "sample-id", "parent_id": "parent-id", "project_id": "project-id",
           "domain_id": "account-id", "data": {"vpc_id": "vpc-id", "nat_gateway_id": "nat-id", "resource_id": "resource-id"}}
    failures = []
    for a in CATALOG:
        try:
            mod = importlib.import_module(f"huaweicloudsdk{a.service}.{a.version}")
            clients = [getattr(mod, n) for n in dir(mod) if n.endswith("Client") and not n.endswith("AsyncClient")]
            assert hasattr(clients[0], snake(a.list_op)), a.list_op
            make_model(mod, a.list_op + "Request", render(a.list_args or {}, ctx))
            if a.delete_op:
                assert hasattr(clients[0], snake(a.delete_op)), a.delete_op
                make_model(mod, a.delete_op + "Request", render(a.delete_args, ctx))
            if a.pre_delete:
                pre_op, pre_args = a.pre_delete
                assert hasattr(clients[0], snake(pre_op)), pre_op
                make_model(mod, pre_op + "Request", render(pre_args, ctx))
            # Resolve the response list and identity path through declared SDK types.
            model = getattr(mod, a.list_op + "Response")
            typename = None
            for part in a.items.split("."):
                typename = model().openapi_types[part]
                if not typename.startswith("list["): model = getattr(mod, typename)
            assert typename.startswith("list["), a.items
            model = getattr(mod, typename[5:-1])
            for part in a.id_path.split("."):
                typename = model().openapi_types[part]
                if typename != "str": model = getattr(mod, typename)
            assert typename == "str", a.id_path
        except Exception as exc:
            failures.append({"adapter": a.key, "error": str(exc)})
    if failures:
        print(json.dumps(failures, indent=2)); return 1
    print(f"OK: {len(CATALOG)} adaptadores conferidos contra os SDKs instalados. Nenhuma API chamada.")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", nargs="?", choices=["plan", "apply", "audit", "selfcheck"], default="plan")
    p.add_argument("--config", default="config.json")
    p.add_argument("--plan", default="plan.json")
    p.add_argument("--output-dir", default="reports")
    p.add_argument("--confirm-domain")
    p.add_argument("--acknowledge-data-loss", action="store_true")
    p.add_argument("--allow-incomplete-inventory", action="store_true",
                   help="Executa somente os alvos conhecidos mesmo com falhas de inventário; resultado continua incompleto.")
    args = p.parse_args(argv)
    if args.command == "selfcheck": return selfcheck()
    cfg = load_config(args.config)
    plan = None
    if args.command == "apply":
        if args.confirm_domain != cfg["domain_id"] or not args.acknowledge_data_loss:
            raise CleanupError("apply exige --confirm-domain ACCOUNT_ID --acknowledge-data-loss.")
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        validate_plan(plan, cfg)
        if plan["errors"] and not args.allow_incomplete_inventory:
            raise CleanupError("Plano tem consultas não verificadas. Corrija permissões/endpoints, ou use --allow-incomplete-inventory para limpeza parcial explícita.")
    sdk = SDK(cfg)
    # Verify identity again even when a plan already contains the account ID.
    scopes, unknown = discover_scopes(sdk, cfg)
    if plan and scopes != plan["scopes"]:
        raise CleanupError("Projetos/regiões mudaram desde o plano. Gere outro plano.")
    out = Path(args.output_dir) / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    out.mkdir(parents=True, mode=0o700)
    logpath = out / "events.jsonl"
    def event(action, **fields):
        entry = {"time": now(), "event": action, **fields}
        with open(logpath, "a", encoding="utf-8") as f:
            os.chmod(logpath, 0o600)
            f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
        print(json.dumps(entry, ensure_ascii=False, default=str), flush=True)
    obs = OBS(sdk, cfg)
    try:
        failures = []
        if args.command == "apply":
            runner = Runner(sdk, cfg, obs, event)
            runner.apply(plan)
            failures = runner.failures
        inv = build_inventory(sdk, cfg, obs, scopes)
        inv["errors"].extend({"kind": "iam.unmapped_project", **u} for u in unknown)
        inv["reconciliation"] = reconciliation(inv)
        if args.command == "plan":
            inv.update(version=VERSION, catalog_hash=digest(serializable()), config_hash=digest(cfg),
                       domain_id=cfg["domain_id"], subscription_action=cfg["subscription_action"])
            inv["integrity_hash"] = digest(inv)
            write_json(args.plan, inv)
        inv["execution_failures"] = failures
        # Subscription rows can be historical/expired; require review instead of
        # guessing status enums or presenting cancellation requests as completion.
        incomplete = bool(inv["errors"] or inv["resources"] or inv["rms"] or inv["billing"]["subscriptions"] or failures
                          or inv["reconciliation"]["billing_unmatched"])
        inv["result"] = "pendencias_ou_cobertura_incompleta" if incomplete else "nenhum_recurso_encontrado_nas_consultas_executadas"
        inv["zero_cost_certified"] = False
        write_json(out / "report.json", inv)
        write_json(out / "coverage.json", {"catalog": serializable(), "known_gaps": KNOWN_GAPS})
        event("finished", command=args.command, resources=len(inv["resources"]), unverified_queries=len(inv["errors"]),
              execution_failures=len(failures), report=str(out / "report.json"), zero_cost_certified=False)
        # plan is a read-only operation; it may succeed while reporting live resources.
        return 2 if (inv["errors"] or (args.command != "plan" and incomplete)) else 0
    finally:
        obs.close()

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(json.dumps({"fatal": error_info(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
