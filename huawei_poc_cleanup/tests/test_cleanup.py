"""Offline behavioral tests: no credentials and no real Huawei Cloud calls."""
import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from types import SimpleNamespace as NS
import tempfile
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cleanup as c
from catalog import BY_KEY, CATALOG

SCOPE = {"region": "ap-southeast-1", "project_id": "project-id", "name": "ap-southeast-1"}
CFG = {**c.default_config(), "domain_id": "a" * 32, "page_size": 2, "poll_seconds": 1, "phase_timeout_seconds": 4}

def resource(kind="ecs.servers", rid="old"):
    return {"kind": kind, "id": rid, "name": rid, "scope": SCOPE, "data": {}, "parent_id": None}

class Pages:
    def __init__(self, pages): self.pages, self.calls = iter(pages), []
    def call(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        v = next(self.pages)
        if isinstance(v, Exception): raise v
        return v

class Clock:
    def __init__(self): self.t = 0
    def monotonic(self): return self.t
    def sleep(self, n): self.t += n

class CoreTests(unittest.TestCase):
    def test_offset_visits_full_last_page_and_terminates(self):
        sdk = Pages([{"items": [{"id": "a"}, {"id": "b"}]}, {"items": [{"id": "c"}]}])
        rows = list(c.read_pages(sdk,"s","v","List","items",page_size=2))
        self.assertEqual([r["id"] for r in rows], ["a","b","c"])
        self.assertEqual([call[0][3]["offset"] for call in sdk.calls],[0,2])

    def test_ecs_page_pagination_uses_one_based_page_numbers(self):
        sdk = Pages([{"items": [{"id": "a"}, {"id": "b"}]}, {"items": [{"id": "c"}, {"id": "d"}]}, {"items": [{"id": "e"}]}])
        rows = list(c.read_pages(sdk,"s","v","List","items",pagination="page",page_size=2))
        self.assertEqual([r["id"] for r in rows], ["a","b","c","d","e"])
        self.assertEqual([call[0][3]["offset"] for call in sdk.calls],[1,2,3])
        self.assertEqual(BY_KEY["ecs.servers"].pagination, "page")

    def test_css_offset_starts_at_one(self):
        sdk = Pages([{"items": [{"id": "a"}, {"id": "b"}]}, {"items": [{"id": "c"}]}])
        list(c.read_pages(sdk,"s","v","List","items",pagination="offset_from_1",page_size=2))
        self.assertEqual([call[0][3]["offset"] for call in sdk.calls],[1,3])
        self.assertEqual(BY_KEY["css.clusters"].pagination, "offset_from_1")

    def test_documented_page_size_limits_are_respected(self):
        self.assertEqual(c.adapter_page_size(BY_KEY["modelarts.notebooks"], 100), 50)
        self.assertEqual(c.adapter_page_size(BY_KEY["modelarts.notebooks"], 30), 20)
        self.assertEqual(c.adapter_page_size(BY_KEY["modelarts.notebooks"], 5), 10)
        for key in ("kafka.instances", "rabbitmq.instances", "rocketmq.instances"):
            self.assertEqual(c.adapter_page_size(BY_KEY[key], 100), 50)
        self.assertEqual(c.adapter_page_size(BY_KEY["ecs.servers"], 100), 100)

    def test_body_offset_does_not_mutate_original_args(self):
        sdk = Pages([{"items": [{"id":"1"},{"id":"2"}]}, {"items": []}])
        args = {"body": {"only_main_resource": 1}}
        list(c.read_pages(sdk,"s","v","List","items",args,pagination="body_offset",page_size=2))
        self.assertEqual(args, {"body": {"only_main_resource": 1}})
        self.assertEqual(sdk.calls[1][0][3]["body"]["offset"],2)

    def test_marker_without_pageinfo_uses_last_id(self):
        sdk = Pages([{"items": [{"id":"1"},{"id":"2"}]}, {"items": []}])
        list(c.read_pages(sdk,"s","v","List","items",pagination="marker",page_size=2))
        self.assertEqual(sdk.calls[1][0][3]["marker"],"2")

    def test_rms_uses_server_marker(self):
        sdk = Pages([{"items": [{"id":"1"}],"page_info":{"next_marker":"opaque"}}, {"items": []}])
        list(c.read_pages(sdk,"s","v","List","items",pagination="marker",page_size=2))
        self.assertEqual(sdk.calls[1][0][3]["marker"],"opaque")

    def test_repeated_page_is_not_reported_as_complete(self):
        page = {"items":[{"id":"a"},{"id":"b"}]}
        with self.assertRaises(c.CleanupError):
            list(c.read_pages(Pages([page,page]),"s","v","List","items",page_size=2))

    def test_missing_list_is_error(self):
        with self.assertRaises(c.CleanupError):
            list(c.read_pages(Pages([{}]),"s","v","List","items"))

    def test_nested_sdk_delete_body(self):
        import huaweicloudsdkecs.v2 as mod
        obj = c.make_model(mod,"DeleteServersRequest",{"body":{"servers":[{"id":"vm"}],"delete_publicip":True,"delete_volume":True}})
        self.assertEqual(obj.body.servers[0].id,"vm")
        self.assertTrue(obj.body.delete_volume)
        with self.assertRaises(c.CleanupError): c.make_model(mod,"DeleteServersRequest",{"typo":True})

    def test_missing_delete_dependency_is_error(self):
        with self.assertRaises(c.CleanupError): c.render({"vpc_id":"$data.vpc_id"},{"data":{}})

    def test_response_tokens_not_persisted(self):
        a = BY_KEY["modelarts.notebooks"]
        row = c.record(a,{"id":"n","name":"n","token":"secret","url":"https://signed-secret","status":"RUNNING"},SCOPE)
        self.assertNotIn("secret", json.dumps(row))

    def test_account_mismatch_aborts_discovery(self):
        with self.assertRaises(c.CleanupError):
            c.discover_scopes(Pages([{"domains":[{"id":"other"}]}]),CFG)

    def test_nonstandard_project_is_not_silently_skipped(self):
        sdk = Pages([{"domains":[{"id":CFG['domain_id']}]}, {"regions":[{"id":"ap-southeast-1"}]},
                     {"projects":[{"id":"p","name":"ap-southeast-1","domain_id":CFG['domain_id']},
                                  {"id":"custom","name":"lab-custom","domain_id":CFG['domain_id']}] }])
        scopes, unknown = c.discover_scopes(sdk, CFG)
        self.assertEqual(scopes[0]['project_id'],'p')
        self.assertEqual(unknown[0]['project_id'],'custom')

    def test_tampered_stale_or_wrong_account_plan_is_rejected(self):
        plan = {"version":c.VERSION,"catalog_hash":c.digest(c.serializable()),"config_hash":c.digest(CFG),
                "domain_id":CFG['domain_id'],"created_at":c.now(),"resources":[]}
        plan['integrity_hash']=c.digest(plan)
        c.validate_plan(plan,CFG)
        bad=copy.deepcopy(plan);bad['resources']=[resource()]
        with self.assertRaises(c.CleanupError): c.validate_plan(bad,CFG)
        bad=copy.deepcopy(plan);bad['domain_id']='x'
        with self.assertRaises(c.CleanupError): c.validate_plan(bad,CFG)
        bad=copy.deepcopy(plan);bad['created_at']=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()
        with self.assertRaises(c.CleanupError): c.validate_plan(bad,CFG)

    def test_apply_refuses_without_explicit_confirmation_before_sdk_init(self):
        with tempfile.TemporaryDirectory() as directory:
            config=Path(directory)/'config.json';config.write_text(json.dumps({'domain_id':CFG['domain_id']}))
            with patch.object(c,'SDK',side_effect=AssertionError('must not initialize SDK')):
                with self.assertRaises(c.CleanupError): c.main(['apply','--config',str(config)])


    def test_saved_parent_id_is_queried_even_after_parent_disappears(self):
        sdk=Pages([{"backups":[{"id":"backup","name":"kept"}]}])
        rows=c.Scanner(sdk,CFG).adapter(BY_KEY["rds.backups"],SCOPE,parent_ids={"deleted-instance"})
        self.assertEqual(rows[0]["id"],"backup")
        self.assertEqual(sdk.calls[0][0][3]["instance_id"],"deleted-instance")

class RunnerTests(unittest.TestCase):
    def run_phase(self, pages, original):
        sdk=Pages([{}]*10); r=c.Runner(sdk,CFG,None,lambda *a,**k:None)
        r.scanner=NS(adapter=lambda *a,**k: next(pages))
        clock=Clock()
        with patch.object(c.time,'monotonic',clock.monotonic),patch.object(c.time,'sleep',clock.sleep):
            ok=r.phase(original)
        return ok,r,sdk

    def test_only_planned_ids_deleted_and_async_request_not_resubmitted(self):
        old=resource();new=resource(rid='new')
        ok,r,sdk=self.run_phase(iter([[old,new],[old,new],[new]]),[old])
        self.assertTrue(ok)
        self.assertEqual(len(sdk.calls),1)
        self.assertEqual(sdk.calls[0][0][3]['body']['servers'],[{'id':'old'}])
        self.assertFalse(sdk.calls[0][1]['read'])

    def test_request_accepted_without_disappearance_is_failure(self):
        old=resource()
        ok,r,sdk=self.run_phase(iter([[old]]*10),[old])
        self.assertFalse(ok)
        self.assertEqual(len(sdk.calls),1)
        self.assertEqual(r.failures[0]['id'],'old')

    def test_forbidden_inventory_is_not_absence(self):
        r=c.Runner(Pages([]),CFG,None,lambda *a,**k:None)
        def fail(*a,**k): raise PermissionError()
        r.scanner=NS(adapter=fail);clock=Clock()
        with patch.object(c.time,'monotonic',clock.monotonic),patch.object(c.time,'sleep',clock.sleep):
            self.assertFalse(r.phase([resource()]))
        self.assertEqual(r.failures[0]['exception'],'PermissionError')

    def test_new_controller_halts_before_cloud_writes(self):
        sdk=Pages([]);r=c.Runner(sdk,CFG,None,lambda *a,**k:None)
        r.scanner=NS(adapter=lambda a,s:[resource('as.groups','new')] if a.key=='as.groups' else [])
        r.apply({'resources':[resource()], 'scopes':[SCOPE], 'billing':{'subscriptions':[]}})
        self.assertEqual(sdk.calls,[])
        self.assertEqual(len(r.failures),1)

    def test_failed_controller_phase_stops_before_ecs_and_obs(self):
        r=c.Runner(Pages([]),CFG,None,lambda *a,**k:None)
        controller=resource('as.groups','controller')
        r.scanner=NS(adapter=lambda a,s:[controller] if a.key=='as.groups' else [])
        called=[]
        def phase(rows):called.extend(rows);return False
        r.phase=phase
        r.apply({'resources':[controller,resource()], 'scopes':[SCOPE], 'billing':{'subscriptions':[]}})
        self.assertEqual([v['kind'] for v in called],['as.groups'])

    def test_subscription_report_never_writes(self):
        sdk=Pages([]);r=c.Runner(sdk,CFG,None,lambda *a,**k:None)
        r.subscriptions({'billing':{'subscriptions':[{'resource_id':'q','is_main_resource':1}]}})
        self.assertFalse(sdk.calls)

    def test_subscription_cancels_main_only_not_unrelated_children(self):
        sdk=Pages([{'order_ids':['order-1']}]);r=c.Runner(sdk,{**CFG,'subscription_action':'unsubscribe'},None,lambda *a,**k:None)
        r.subscriptions({'billing':{'subscriptions':[{'resource_id':'main','is_main_resource':1}, {'resource_id':'child','is_main_resource':0}]}})
        self.assertEqual(len(sdk.calls),1)
        self.assertEqual(sdk.calls[0][0][3]['body']['resource_ids'],['main'])
        self.assertEqual(sdk.calls[0][0][3]['body']['unsubscribe_type'],1)

    def test_periodic_cce_presets_before_subscription_cancellation(self):
        sdk=Pages([{}, {'order_ids':['order']}])
        r=c.Runner(sdk,{**CFG,'subscription_action':'unsubscribe'},None,lambda *a,**k:None)
        cluster=resource('cce.clusters','cluster');cluster['data']={'billing_mode':1}
        r.scanner=NS(adapter=lambda a,s:[cluster] if a.key=='cce.clusters' else [])
        r.phase=lambda rows:False
        r.apply({'resources':[cluster],'scopes':[SCOPE],'billing':{'subscriptions':[{'resource_id':'cluster','is_main_resource':1}]}})
        self.assertEqual(sdk.calls[0][0][2],'DeleteCluster')
        self.assertEqual(sdk.calls[0][0][3]['tobedeleted'],'true')
        self.assertEqual(sdk.calls[1][0][2],'CancelResourcesSubscription')

class FakeOBS:
    def __init__(self, versions=1200, markers=7, uploads=1005, partial=False, owner=CFG['domain_id']):
        self.versions=[NS(key=f'k/{i} !é',versionId=f'v{i}',size=3) for i in range(versions)]
        self.markers=[NS(key=f'm{i}',versionId=f'mv{i}',size=0) for i in range(markers)]
        self.uploads=[NS(key=f'u{i}',uploadId=f'up{i}') for i in range(uploads)]
        self.partial,self.owner=partial,owner
        self.exists=True;self.batches=[];self.aborted=[]
    def resp(self,body=None,status=200):return NS(status=status,body=body,errorCode='Denied',requestId='r')
    def listBuckets(self,**kwargs):
        return self.resp(NS(buckets=[NS(name='bucket',location='ap-southeast-1')] if self.exists else [],
                            owner=NS(owner_id=self.owner),isTruncated=False))
    def listMultipartUploads(self,bucket,params):return self.resp(NS(upload=self.uploads[:1000],isTruncated=len(self.uploads)>1000))
    def abortMultipartUpload(self,bucket,key,uploadId):
        self.uploads=[u for u in self.uploads if u.uploadId!=uploadId];self.aborted.append(uploadId);return self.resp()
    def listVersions(self,bucket,params):
        vs=self.versions[:1000];ms=self.markers[:1000-len(vs)]
        return self.resp(NS(versions=vs,markers=ms,head=NS(isTruncated=len(self.versions)+len(self.markers)>1000)))
    def deleteObjects(self,bucket,req):
        self.batches.append([(o.key,o.versionId) for o in req.objects])
        if self.partial: return self.resp(NS(error=[NS(code='AccessDenied')],deleted=[]))
        ids={o.versionId for o in req.objects}
        self.versions=[v for v in self.versions if v.versionId not in ids]
        self.markers=[v for v in self.markers if v.versionId not in ids]
        return self.resp(NS(error=[],deleted=list(req.objects)))
    def listObjects(self,*args,**kwargs):return self.resp(NS(contents=self.versions,is_truncated=False))
    def deleteBucket(self,bucket):self.exists=False;return self.resp()

class OBSTests(unittest.TestCase):
    def wrapper(self,fake):
        wrapper=c.OBS.__new__(c.OBS);wrapper.cfg=CFG
        wrapper.client=lambda region=None:fake
        return wrapper
    def bucket(self):return {'id':'bucket','scope':{'region':'ap-southeast-1','project_id':'global'}}
    def test_paginated_versions_delete_markers_and_multipart_are_fully_drained(self):
        fake=FakeOBS();obs=self.wrapper(fake)
        obs.purge(self.bucket(),lambda *a,**k:None)
        self.assertFalse(fake.exists)
        self.assertEqual(len(fake.aborted),1005)
        self.assertEqual(sum(map(len,fake.batches)),1207)
        self.assertTrue(all(len(b)<=1000 for b in fake.batches))
    def test_partial_http_200_delete_does_not_delete_bucket(self):
        fake=FakeOBS(versions=2,markers=0,uploads=0,partial=True)
        with self.assertRaises(c.CleanupError):self.wrapper(fake).purge(self.bucket(),lambda *a,**k:None)
        self.assertTrue(fake.exists)
    def test_permission_denied_is_error(self):
        with self.assertRaises(c.CleanupError):c.OBS.check(NS(status=403,errorCode='AccessDenied',requestId='r'))
    def test_cross_account_bucket_owner_is_rejected(self):
        fake=FakeOBS(owner='other')
        with self.assertRaises(c.CleanupError):list(self.wrapper(fake).buckets())
    def test_literal_null_version_id_is_preserved(self):
        fake=FakeOBS(versions=1,markers=0,uploads=0);fake.versions[0].versionId='null'
        self.wrapper(fake).purge(self.bucket(),lambda *a,**k:None)
        self.assertEqual(fake.batches[0][0][1],'null')


class EndToEndTests(unittest.TestCase):
    def test_plan_and_empty_apply_without_network_or_cloud_writes(self):
        class EmptySDK:
            def __init__(self,cfg):self.cfg=cfg
            def call(self,service,version,op,args,scope=None,read=True):
                if not read:raise AssertionError("unexpected cloud write")
                if op=="KeystoneListAuthDomains":return {"domains":[{"id":CFG["domain_id"]}]}
                if op=="KeystoneListRegions":return {"regions":[{"id":SCOPE["region"]}]}
                if op=="KeystoneListProjects":return {"projects":[{"id":SCOPE["project_id"],"name":SCOPE["name"],"domain_id":CFG["domain_id"]}]}
                if op=="ListAllResources":return {"resources":[]}
                if op=="ListCustomerselfResourceRecords":return {"fee_records":[]}
                if op=="ListPayPerUseCustomerResources":return {"data":[]}
                a=next(a for a in CATALOG if (a.service,a.version,a.list_op)==(service,version,op))
                data={};dest=data;parts=a.items.split(".")
                for field in parts[:-1]:dest[field]={};dest=dest[field]
                dest[parts[-1]]=[]
                return data
        class EmptyOBS:
            def __init__(self,*a):pass
            def buckets(self):return iter([])
            def close(self):pass
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);config=root/'config.json';plan=root/'plan.json';out=root/'reports'
            config.write_text(json.dumps({'domain_id':CFG['domain_id']}))
            with patch.object(c,'SDK',EmptySDK),patch.object(c,'OBS',EmptyOBS),patch('builtins.print'):
                common=['--config',str(config),'--plan',str(plan),'--output-dir',str(out)]
                self.assertEqual(c.main(['plan']+common),0)
                saved=json.loads(plan.read_text());c.validate_plan(saved,c.load_config(config))
                self.assertEqual(c.main(['apply']+common+['--confirm-domain',CFG['domain_id'],'--acknowledge-data-loss']),0)
            reports=list(out.glob('*/report.json'))
            self.assertEqual(len(reports),2)
            self.assertTrue(all(json.loads(p.read_text())['zero_cost_certified'] is False for p in reports))

if __name__=='__main__':unittest.main()
