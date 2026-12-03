const fs = require('fs');
const vm = require('vm');
const path = require('path');
const root = path.resolve(__dirname, '..');
const code=fs.readFileSync(root+'/postman/pre_request_guard.js','utf8');
const base={region:'ap-southeast-1',control_endpoint:'https://modelarts.ap-southeast-1.myhuaweicloud.com',project_id:'example-project',iam_token:'example-not-real',allow_mutation:'false',confirm_project_id:'',destructive_base_url:'',custom_endpoint_id:'example-endpoint',key_id:'example-key'};
const endpoint='/v1/example-project/maas/services/custom-endpoint/endpoint/example-endpoint';
const key='/v1/example-project/maas/api-auth/api-keys/example-key';
function run(method,url,changes){let skipped=false;const env={...base,...changes};vm.runInNewContext(code,{pm:{environment:{get:k=>env[k]},request:{method,url:{toString:()=>url}},execution:{skipRequest:()=>{skipped=true;}}},console:{warn:()=>{}}});return skipped;}
const enabled={allow_mutation:'true',confirm_project_id:'example-project',destructive_base_url:base.control_endpoint};
const cases=[
 ['read_with_valid_local_vars','GET',endpoint,{},false],
 ['read_without_token','GET',endpoint,{iam_token:''},true],
 ['wrong_region','GET',endpoint,{region:'sa-brazil-1'},true],
 ['wrong_host','GET',endpoint,{control_endpoint:'https://example.invalid'},true],
 ['delete_default_denied','DELETE',endpoint,{},true],
 ['put_default_denied','PUT',endpoint,{},true],
 ['ack_without_explicit_host','DELETE',endpoint,{allow_mutation:'true',confirm_project_id:'example-project'},true],
 ['wrong_project_confirmation','DELETE',endpoint,{...enabled,confirm_project_id:'different'},true],
 ['explicit_delete','DELETE',endpoint,enabled,false],
 ['explicit_deactivate','PUT',endpoint,enabled,false],
 ['missing_endpoint_id','DELETE',endpoint,{...enabled,custom_endpoint_id:''},true],
 ['missing_key_id','DELETE',key,{...enabled,key_id:''},true],
 ['explicit_key_delete','DELETE',key,enabled,false]
];
const results=cases.map(([name,method,url,changes,expected])=>({name,passed:run(method,url,changes)===expected}));
const report={checked_on:'2026-12-03',tests:results.length,passed:results.every(x=>x.passed),method:'isolated JavaScript VM with mocked Postman context',live_requests_sent:false,results};
if(!report.passed)throw Error(JSON.stringify(report));
const output = process.argv[2] || path.join(root,'reports','postman_guard_validation.json');
fs.mkdirSync(path.dirname(output), {recursive:true});
fs.writeFileSync(output,JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report));
