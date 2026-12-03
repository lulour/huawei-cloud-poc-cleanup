# MaaS: API reference and test

Edition 01, 2026-12-03. Support material based on the Huawei Cloud references, prepared for Luciano Lourenço's PoC. It is not an official Huawei publication. The examples were not executed on a real account. Portuguese version: MAAS_REFERENCIA_HUAWEI.md (PDF/Word in Portuguese).

## 1. Description and validation result

**There are official MaaS management APIs. They were not implemented in the previous script.** The review confirmed five operations relevant to the PoC teardown: endpoint query, endpoint deactivation, endpoint deletion, key query and key deletion. The list is in the [MaaS API Overview](https://support.huaweicloud.com/intl/en-us/api-maas/api-maas-0002.html).

This kit offers REST examples and a Postman collection to test these five operations. They remain separate from cleanup.py. The engine contains an explicit record of this gap in known_coverage_gaps; running its apply must not be read as automatic MaaS cleanup.

| Layer | What the material contains | Execution status |
| --- | --- | --- |
| ModelArts | ListInferServices, StopInferService, BatchDeleteInferServices and other catalog adapters | Implemented in the engine; local test with simulated responses |
| MaaS, endpoints | Query GET, PUT with deactivate and DELETE | REST and Postman examples; no automatic integration |
| MaaS, keys | GET of the v2 list and DELETE of the v1 key | REST and Postman examples; no automatic integration |
| Model inference | There is no text-generation call in the collection | Not executed; avoids using inference as a management test |

The product catalog differs from the API catalog: the existence of a ModelArts adapter does not prove coverage of all of MaaS. The collection uses management IDs and does not depend on selecting a model such as DeepSeek or GLM to call inference.

## 2. Restrictions and prerequisites

The official pages of the three endpoint operations indicate support in CN-Hong Kong. In this collection, the target is fixed to ap-southeast-1. The key pages consulted do not show the same restriction; fixing the collection to that region is a scope choice of the example, not a statement of regional exclusivity of the key APIs.

The [MaaS authentication guide](https://support.huaweicloud.com/intl/en-us/api-maas/api-maas-0005.html) specifies a project-scoped IAM token sent in X-Auth-Token. This token differs from the API key used to call models and from the Security Token that comes with temporary AK/SK credentials. Obtain the token from IAM following the official procedure; do not save passwords or tokens in distributed examples.

Use a PoC account and disposable IDs. The region, project, management endpoint and permissions must match the token. The collection uses as management address the ModelArts endpoint shown in the official authentication example:

```text
https://modelarts.ap-southeast-1.myhuaweicloud.com
```

Confirm this address in the references published for your environment. The inference address in a model's metadata must not automatically replace the management address. If your environment requires another endpoint, review the documentation and the example before changing the collection's guard.

## 3. Overview of the operations

| Official operation | Method | Success response |
| --- | --- | --- |
| Querying Custom Endpoints | GET | 200, with items and total |
| Enabling or Disabling an Endpoint | PUT | 204, no content |
| Deleting an Endpoint | DELETE | 204, no content |
| Querying the API Key List | GET | 200, with api_key_list |
| Deleting an API Key | DELETE | 200, with result=success |

The method and URI version of the key listing differ from the deletion: the query is v2 and the deletion is v1. Do not unify these versions when building requests. All requests use HTTPS and the real Project ID in the path.

## 4. Endpoint query

### Description and URI

Queries the custom endpoints. Reference: [Querying Custom Endpoints](https://support.huaweicloud.com/intl/en-us/api-maas/api-maas-0015.html).

```http
GET /v1/{project_id}/maas/services/custom-endpoint/endpoint
X-Auth-Token: {iam_token}
```

Path parameter: project_id, required. The response has items, total and count. Each item may contain id, endpoint_name, status and source. The source values distinguish MaaS and ModelArts origins, which are billed under different services.

### Verification

Check HTTP 200 and the items list. The collection checks whether the number of items matches the returned total. The consulted page declares no pagination parameters for this operation; if the result comes back incomplete, do not invent offset/marker. Record the divergence and confirm the API contract for your region.

## 5. Endpoint deactivation and deletion

### Deactivate

Reference: [Enabling or Disabling an Endpoint](https://support.huaweicloud.com/intl/en-us/api-maas/api-maas-0017.html). The value for deactivation is deactivate, not stop, disable or false.

```http
PUT /v1/{project_id}/maas/services/custom-endpoint/control/{custom_endpoint_id}
X-Auth-Token: {iam_token}
Content-Type: application/json

{"action": "deactivate"}
```

### Delete

Reference: [Deleting an Endpoint](https://support.huaweicloud.com/intl/en-us/api-maas/api-maas-0016.html).

```http
DELETE /v1/{project_id}/maas/services/custom-endpoint/endpoint/{custom_endpoint_id}
X-Auth-Token: {iam_token}
```

Both operations require project_id and custom_endpoint_id. The documents indicate HTTP 204 on success. To confirm deletion, run the query again and check that the ID does not appear. HTTP 401, 403 or 404 is not, by itself, confirmation of absence: an authentication error may also be returned as an error by this API.

Deactivating or removing the entry point does not prove that an associated ModelArts service stopped consuming resources. Check the backend and its billing separately.

## 6. API key query and deletion

### Query

Reference: [Querying the API Key List](https://support.huaweicloud.com/intl/en-us/api-maas/ListApiKeysV2.html). Published permission: modelarts:apiKey:list.

```http
GET /v2/{project_id}/maas/api-auth/api-keys?offset=0&limit=30&order=desc&sort_by=create_at
X-Auth-Token: {iam_token}
```

The response contains api_key_list.items and api_key_list.total. Do not use the masked api_key or mask field as an identifier for deletion. The required parameter is the item's id.

The collection queries one page. If items.length is lower than total, the completeness test deliberately fails. Continue with new offsets according to the contract, without concluding that the first page contains every key. There is no automatic pagination nor batch deletion in the collection.

### Delete

Reference: [Deleting an API Key](https://support.huaweicloud.com/intl/en-us/api-maas/DeleteApiKey.html). Published permission: modelarts:apiKey:delete.

```http
DELETE /v1/{project_id}/maas/api-auth/api-keys/{key_id}
X-Auth-Token: {iam_token}
```

The expected response is HTTP 200 and result=success. Repeat the query to check the absence of the ID. Deletion is permanent and revokes the accesses associated with the key. It does not replace the review of dedicated capacity, contracts or other access credentials.

## 7. Procedure with the Postman collection

### Prepare

Import the two files in the postman folder: Huawei_MaaS_Management.postman_collection.json and Huawei_MaaS.postman_environment.json. Select the imported environment. The collection has two folders, one for queries and one for manual changes.

| Variable | How to fill it |
| --- | --- |
| region | ap-southeast-1 in this example |
| control_endpoint | HTTPS management address of the example |
| project_id | Real ID of the token's project |
| iam_token | Local IAM token, never exported filled in |
| custom_endpoint_id | Exact ID of the disposable endpoint, when needed |
| key_id | Exact ID of the disposable key, when needed |
| allow_mutation | false initially |
| confirm_project_id | Empty initially |
| destructive_base_url | Empty initially |

### Query

Run the requests in folder 01 individually. The collection does not query models through chat/completions. Inspect the IDs and responses before any change. Do not use the content of a fictitious example as a real target.

### Change a disposable target

For an individual change request, fill in the specific ID, set allow_mutation=true, repeat project_id in confirm_project_id and copy the control_endpoint address to destructive_base_url. The collection blocks PUT and DELETE while these conditions are not met.

The guards are local conventions of the example and do not independently validate the token's identity. Real authorizations are checked by Huawei. The absence of a destructive host by default avoids building a valid change URL without explicit configuration. The pre-request script uses pm.execution.skipRequest, according to the [Postman documentation](https://learning.postman.com/docs/tests-and-scripts/write-scripts/postman-sandbox-reference/pm-execution/).

Do not run the whole change folder in sequence on an account in use. Send one request at a time on the disposable target; query afterwards to check the effect. When finished, set allow_mutation back to false, clear destructive_base_url and remove the token from the local environment before exporting evidence.

## 8. Billing termination and acceptance criteria

The [MaaS billing guide](https://support.huaweicloud.com/intl/zh-cn/price-maas/price-maas-0013.html) advises stopping or deleting the billed services and ensuring that the Token APIs are no longer called. This also requires reviewing who makes the calls: applications, LiteLLM or other clients that may be outside the account.

To record the PoC as closed, check endpoints, access keys, backend services, pools/dedicated capacity, persistent data and contracts. Removing an API key or endpoint does not certify zero cost of the account. Earlier consumption and delayed postings must be distinguished from new consumption.

The validation of this delivery covered the existence and contract of the five APIs in official documentation, the correspondence of the examples and local tests of the collection's guards. There was no real MaaS authentication, listing of your account's resources, model inference, deletion or contract cancellation.

## 9. Evidence and traceability

VALIDACAO_APIS_MAAS.json and REFERENCIAS_HUAWEI.csv record the sources consulted on 2026-12-03. OPERACOES_SDK_HUAWEI.csv/JSON map 102 operation occurrences of the 50 adapters through the metadata of the official SDKs, without validating regional availability or permissions on an account.

The MaaS examples are separate from the engine (version 1.1.0), which records this gap in the inventory.

Optional test of the guards: node postman/test_guard.cjs. It uses a simulated Postman, sends no HTTP and writes reports/postman_guard_validation.json. Node.js is not needed for cleanup.py nor to import the collection.
