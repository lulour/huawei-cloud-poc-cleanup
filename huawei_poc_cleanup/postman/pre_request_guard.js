const env = (name) => pm.environment.get(name);
const method = pm.request.method;
const mutation = method === 'PUT' || method === 'DELETE';
let reason = '';
if (env('region') !== 'ap-southeast-1') reason = 'Collection limited to the documented CN-Hong Kong target.';
if (env('control_endpoint') !== 'https://modelarts.ap-southeast-1.myhuaweicloud.com') reason = 'Use the documented control endpoint for this collection.';
if (!env('project_id') || !env('iam_token')) reason = 'Set project_id and a project-scoped IAM token locally.';
if (pm.request.url.toString().includes('custom-endpoint') && mutation && !env('custom_endpoint_id')) reason = 'Set the exact disposable endpoint ID.';
if (method === 'DELETE' && pm.request.url.toString().includes('api-keys/') && !env('key_id')) reason = 'Set the exact disposable API key ID.';
if (mutation && (env('allow_mutation') !== 'true' || !env('confirm_project_id') || env('confirm_project_id') !== env('project_id'))) reason = 'Mutation blocked: enable explicitly and repeat project_id.';
if (mutation && env('destructive_base_url') !== env('control_endpoint')) reason = 'Mutation blocked: destructive_base_url must explicitly equal control_endpoint.';
if (reason) {
  console.warn(reason);
  pm.execution.skipRequest();
}
