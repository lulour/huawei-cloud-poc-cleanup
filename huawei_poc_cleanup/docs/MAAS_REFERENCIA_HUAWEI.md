# MaaS: referência de APIs e teste

Edição 01, 03/12/2026. Material de apoio baseado nas referências Huawei Cloud, preparado para a PoC de Luciano Lourenço. Não é uma publicação oficial da Huawei. Os exemplos não foram executados em uma conta real.

## 1. Descrição e resultado da validação

**Há APIs oficiais de gerenciamento do MaaS. Elas não estavam implementadas no script anterior.** A revisão confirmou cinco operações pertinentes ao encerramento da PoC: consulta de endpoints, desativação de endpoint, exclusão de endpoint, consulta de chaves e exclusão de chave. A relação está no [API Overview do MaaS](https://support.huaweicloud.com/intl/en-us/api-maas/api-maas-0002.html).

Este kit oferece exemplos REST e uma coleção Postman para testar essas cinco operações. Elas continuam separadas de cleanup.py. O motor contém um registro explícito dessa lacuna em known_coverage_gaps; executar seu apply não deve ser interpretado como limpeza automática do MaaS.

| Camada | O que há no material | Estado de execução |
| --- | --- | --- |
| ModelArts | ListInferServices, StopInferService, BatchDeleteInferServices e outros adaptadores do catálogo | Implementados no motor; teste local com respostas simuladas |
| MaaS, endpoints | GET de consulta, PUT com deactivate e DELETE | Exemplos REST e Postman; sem integração automática |
| MaaS, chaves | GET da lista v2 e DELETE da chave v1 | Exemplos REST e Postman; sem integração automática |
| Inferência de modelos | Não há chamada de geração de texto na coleção | Não executada; evita usar inferência como teste de gerenciamento |

O catálogo de produtos é diferente do catálogo de APIs: a existência de um adaptador ModelArts não comprova cobertura de todo o MaaS. A coleção usa IDs de gerenciamento e não depende de selecionar um modelo como DeepSeek ou GLM para chamar inferência.

## 2. Restrições e pré-requisitos

As páginas oficiais das três operações de endpoints indicam suporte em CN-Hong Kong. Nesta coleção, o alvo é fixado em ap-southeast-1. As páginas de chaves consultadas não apresentam a mesma restrição; fixar a coleção nessa região é uma escolha de escopo do exemplo, não uma declaração de exclusividade regional das APIs de chaves.

O [guia de autenticação MaaS](https://support.huaweicloud.com/intl/en-us/api-maas/api-maas-0005.html) especifica token IAM com escopo de projeto, enviado em X-Auth-Token. Esse token é diferente da API key usada para chamar modelos e diferente do Security Token que acompanha credenciais AK/SK temporárias. Obtenha o token pelo IAM conforme o procedimento oficial; não salve senha ou token em exemplos distribuídos.

Use uma conta de PoC e IDs descartáveis. A região, o projeto, o endpoint de gerenciamento e as permissões precisam corresponder ao token. A coleção usa como endereço de gerenciamento o endpoint ModelArts mostrado no exemplo oficial de autenticação:

```text
https://modelarts.ap-southeast-1.myhuaweicloud.com
```

Confirme esse endereço nas referências publicadas para seu ambiente. O endereço de inferência presente nos metadados de um modelo não deve ser substituído automaticamente no endereço de gerenciamento. Caso o seu ambiente exija outro endpoint, revise a documentação e o exemplo antes de alterar o bloqueio da coleção.

## 3. Visão geral das operações

| Operação oficial | Método | Resposta de sucesso |
| --- | --- | --- |
| Querying Custom Endpoints | GET | 200, com items e total |
| Enabling or Disabling an Endpoint | PUT | 204, sem conteúdo |
| Deleting an Endpoint | DELETE | 204, sem conteúdo |
| Querying the API Key List | GET | 200, com api_key_list |
| Deleting an API Key | DELETE | 200, com result=success |

O método e a versão da URI de listagem de chaves diferem da exclusão: a consulta é v2 e a exclusão é v1. Não uniformize essas versões ao montar requisições. Todas as requisições usam HTTPS e o Project ID real no caminho.

## 4. Consulta de endpoints

### Descrição e URI

Consulta os endpoints customizados. Referência: [Querying Custom Endpoints](https://support.huaweicloud.com/intl/en-us/api-maas/api-maas-0015.html).

```http
GET /v1/{project_id}/maas/services/custom-endpoint/endpoint
X-Auth-Token: {iam_token}
```

Parâmetro de caminho: project_id, obrigatório. A resposta possui items, total e count. Cada item pode trazer id, endpoint_name, status e source. Os valores de source distinguem origens MaaS e ModelArts, que têm faturamento em serviços diferentes.

### Verificação

Confira HTTP 200 e a lista items. A coleção verifica se a quantidade de itens corresponde ao total retornado. A página consultada não declara parâmetros de paginação para essa operação; se o resultado vier incompleto, não invente offset/marker. Registre a divergência e confirme o contrato da API para sua região.

## 5. Desativação e exclusão de endpoint

### Desativar

Referência: [Enabling or Disabling an Endpoint](https://support.huaweicloud.com/intl/en-us/api-maas/api-maas-0017.html). O valor para desativação é deactivate, não stop, disable ou false.

```http
PUT /v1/{project_id}/maas/services/custom-endpoint/control/{custom_endpoint_id}
X-Auth-Token: {iam_token}
Content-Type: application/json

{"action": "deactivate"}
```

### Excluir

Referência: [Deleting an Endpoint](https://support.huaweicloud.com/intl/en-us/api-maas/api-maas-0016.html).

```http
DELETE /v1/{project_id}/maas/services/custom-endpoint/endpoint/{custom_endpoint_id}
X-Auth-Token: {iam_token}
```

Ambas as operações exigem project_id e custom_endpoint_id. Os documentos indicam HTTP 204 em caso de sucesso. Para confirmar exclusão, execute novamente a consulta e verifique que o ID não aparece. HTTP 401, 403 ou 404 não é, isoladamente, confirmação de ausência: um erro de autenticação também pode ser retornado como erro nessa API.

Desativar ou remover o ponto de entrada não comprova que um serviço ModelArts associado deixou de consumir recursos. Verifique o backend e seu faturamento separadamente.

## 6. Consulta e exclusão de chaves de API

### Consultar

Referência: [Querying the API Key List](https://support.huaweicloud.com/intl/en-us/api-maas/ListApiKeysV2.html). Permissão publicada: modelarts:apiKey:list.

```http
GET /v2/{project_id}/maas/api-auth/api-keys?offset=0&limit=30&order=desc&sort_by=create_at
X-Auth-Token: {iam_token}
```

A resposta contém api_key_list.items e api_key_list.total. Não use o campo mascarado api_key ou mask como identificador para exclusão. O parâmetro necessário é o id do item.

A coleção consulta uma página. Se items.length for menor que total, o teste de completude falha deliberadamente. Continue com novos offsets conforme o contrato, sem concluir que a primeira página contém todas as chaves. Não há paginação automática nem exclusão em lote na coleção.

### Excluir

Referência: [Deleting an API Key](https://support.huaweicloud.com/intl/en-us/api-maas/DeleteApiKey.html). Permissão publicada: modelarts:apiKey:delete.

```http
DELETE /v1/{project_id}/maas/api-auth/api-keys/{key_id}
X-Auth-Token: {iam_token}
```

A resposta esperada é HTTP 200 e result=success. Repita a consulta para conferir a ausência do ID. A exclusão é permanente e revoga os acessos associados à chave. Ela não substitui a revisão de capacidade dedicada, contratos ou outras credenciais de acesso.

## 7. Procedimento com a coleção Postman

### Preparar

Importe os dois arquivos da pasta postman: Huawei_MaaS_Management.postman_collection.json e Huawei_MaaS.postman_environment.json. Selecione o ambiente importado. A coleção tem duas pastas, uma de consultas e outra de alterações manuais.

| Variável | Como preencher |
| --- | --- |
| region | ap-southeast-1 neste exemplo |
| control_endpoint | Endereço HTTPS de gerenciamento do exemplo |
| project_id | ID real do projeto do token |
| iam_token | Token IAM local, sem exportá-lo preenchido |
| custom_endpoint_id | ID exato do endpoint descartável, quando necessário |
| key_id | ID exato da chave descartável, quando necessário |
| allow_mutation | false inicialmente |
| confirm_project_id | Vazio inicialmente |
| destructive_base_url | Vazio inicialmente |

### Consultar

Execute individualmente as requisições da pasta 01. A coleção não consulta modelos por chat/completions. Inspecione os IDs e as respostas antes de qualquer alteração. Não use o conteúdo de um exemplo fictício como alvo real.

### Alterar um alvo descartável

Para uma requisição individual de alteração, preencha o ID específico, defina allow_mutation=true, repita project_id em confirm_project_id e copie o endereço de control_endpoint para destructive_base_url. A coleção bloqueia PUT e DELETE enquanto essas condições não forem atendidas.

Os bloqueios são convenções locais do exemplo e não validam, de forma independente, a identidade do token. As autorizações reais são verificadas pela Huawei. A ausência de host destrutivo por padrão evita montar uma URL válida de alteração sem configuração explícita. O pre-request script usa pm.execution.skipRequest, conforme a [documentação do Postman](https://learning.postman.com/docs/tests-and-scripts/write-scripts/postman-sandbox-reference/pm-execution/).

Não execute toda a pasta de alterações em sequência sobre uma conta em uso. Envie uma requisição de cada vez no alvo descartável; consulte depois para verificar o efeito. Ao terminar, volte allow_mutation para false, limpe destructive_base_url e remova o token do ambiente local antes de exportar evidências.

## 8. Encerramento de cobrança e critérios de aceite

O [guia de cobrança MaaS](https://support.huaweicloud.com/intl/zh-cn/price-maas/price-maas-0013.html) orienta interromper ou excluir os serviços cobrados e garantir que as APIs de Tokens não continuem sendo chamadas. Isso exige revisar também quem faz as chamadas: aplicações, LiteLLM ou outros clientes que possam estar fora da conta.

Para registrar a PoC como encerrada, confira endpoints, chaves de acesso, serviços de backend, pools/capacidade dedicada, dados persistentes e contratos. A remoção de uma API key ou endpoint não certifica custo zero da conta. Consumo anterior e lançamentos com atraso precisam ser distinguidos de consumo novo.

A validação desta entrega abrangeu a existência e o contrato das cinco APIs em documentação oficial, a correspondência dos exemplos e testes locais dos bloqueios da coleção. Não houve autenticação real no MaaS, listagem de recursos da sua conta, inferência de modelo, exclusão nem cancelamento de contrato.

## 9. Evidências e rastreabilidade

VALIDACAO_APIS_MAAS.json e REFERENCIAS_HUAWEI.csv registram as fontes consultadas em 03/12/2026. OPERACOES_SDK_HUAWEI.csv/JSON mapeiam 102 ocorrências de operações dos 50 adaptadores pelos metadados dos SDKs oficiais, sem validar disponibilidade regional ou permissões em uma conta.

Os exemplos MaaS são separados do motor 1.0.1, que registra essa lacuna no inventário.

Teste opcional dos bloqueios: node postman/test_guard.cjs. Usa Postman simulado, não envia HTTP e grava reports/postman_guard_validation.json. Node.js é dispensável para cleanup.py e para importar a coleção.
