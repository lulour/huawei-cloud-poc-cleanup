# Encerramento de PoCs — Huawei Cloud pública

Versão 1.1.0 • Preparado em 03/12/2026 • Python 3.10+ • Conta exclusiva de PoC, estação internacional com endpoints `myhuaweicloud.com`. English version: `README.en.md`.

O pacote fornece um script executável para inventariar e excluir recursos de PoC, esvaziar e excluir buckets OBS e auditar pendências. Há **50 adaptadores de inventário de serviços, dos quais 49 possuem ação automática**, além do tratamento específico de OBS e de assinaturas no Billing Center. A matriz exata está em `coverage.csv`.

**Esta versão não cobre universalmente todos os produtos/tipos de recurso da Huawei Cloud e não certifica custo zero.** Para atender à totalidade de uma conta concreta, execute o inventário, confira os serviços presentes e resolva as pendências e lacunas indicadas. Sem inventariar a conta, prometer cobertura integral seria incorreto. APIs disponíveis, autorizações, versões e retenções variam entre regiões.

## Menu interativo (recomendado)

```bash
python menu.py              # menu com os 16 passos e o status de cada um
python menu.py --lang en    # menu, e-mails e aceite em inglês (English: README.en.md)
python menu.py --list       # apenas lista os passos e o status registrado
python menu.py --run 1,3-4  # executa passos não interativos sem abrir o menu
```

| Passo | O que faz | Nuvem |
| --- | --- | --- |
| 1–4 | Integridade, dependências, testes locais e relatório fictício | Não |
| 5 | Cria `config.json` e define o tratamento das assinaturas | Não |
| 6 | **Agenda o encerramento**: datas, alertas, destinatários e SMTP (`schedule.json`) | Não |
| 7 | **Exibe o termo (disclaimer) e registra o aceite** do agendamento | Não |
| 8 | Instala/remove o agendador diário do sistema, envia e-mail de teste ou simula o próximo alerta | Não |
| 9 | Status do agendamento, envio de aviso pendente e marcação de concluído | Não |
| 10–11 | Gera e revisa o plano (somente leitura) | Sim |
| 12 | Exclusão manual: novo aceite de execução + apply | Sim, destrutivo |
| 13 | **Encerramento guiado**: plano → revisão → aceite de execução → apply → auditoria, com credenciais digitadas uma vez | Sim, destrutivo |
| 14–16 | Auditoria, resumo do último relatório e teste do bloqueio Postman MaaS | 14: sim |

O menu orquestra os auxiliares (`tools/*.py` e `cleanup.py`), não pede nem grava AK/SK (isso continua com `tools/cloud_session.py`) e registra o status dos passos em `reports/menu_state.json`. Ao abrir, ele exibe o aviso de exclusão permanente, oferece o termo de aceite se ainda não houver aceite para o agendamento e envia avisos pendentes caso a máquina estivesse desligada no horário do agendador. Os passos de nuvem e de exclusão só rodam no modo interativo.

## Agendamento do encerramento e alertas

O agendamento define a data de encerramento da PoC e quando avisar. Exemplo: PoC de 30 dias com encerramento em **03/01/2027** e aviso **3 dias antes**, em **31/12/2026**.

| Momento | O que acontece |
| --- | --- |
| Data − N dias (`alert_days_before`, ex.: `[3]` ou `[7, 3, 1]`) | E-mail de alerta para cliente, parceiro e atendimento |
| Data programada | E-mail "encerramento programado para HOJE" com instruções do passo 13 |
| Depois da data | Lembrete a cada `overdue_reminder_days` dias até o encerramento ser marcado como concluído |

Como funciona:

1. O passo 6 grava `schedule.json` (modelo: `schedule.example.json`). A senha SMTP não fica nesse arquivo: o kit a lê de `POC_SMTP_PASSWORD` ou de `secrets/smtp_password` (permissão 0600), necessária para o agendador enviar sem ninguém presente. Prefira uma senha de app.
2. O passo 8 instala uma tarefa diária no próprio computador (crontab no Linux/macOS, Agendador de Tarefas no Windows) que roda `python tools/poc_schedule.py tick` no horário `notify_time`. Cada execução envia no máximo um aviso e não repete avisos já enviados. Se o envio falhar, ele é repetido na próxima execução.
3. **A exclusão não é automática.** Ela exige credenciais da nuvem, que o kit não grava. Na data programada, um responsável executa o passo 13. O agendador só controla datas e e-mails.

A máquina precisa estar ligada no horário. Se estiver desligada, o próximo disparo, ou a abertura do menu, envia somente o aviso mais relevante (por exemplo, depois da data, apenas o de atraso). Comandos úteis:

```bash
python tools/poc_schedule.py status                    # fase, dias restantes, aviso pendente
python tools/poc_schedule.py tick --dry-run --today 2026-12-31   # simula o aviso de uma data
python tools/poc_schedule.py test-email                # envia um e-mail de teste
python tools/poc_schedule.py complete                  # marca como concluído e encerra os alertas
python tools/poc_schedule.py uninstall                 # remove a tarefa diária
```

## Termo de aceite (disclaimer)

O texto está em `docs/DISCLAIMER.pt-BR.md` e `docs/DISCLAIMER.en.md`. **Ele é um modelo e deve ser revisado pelo jurídico do parceiro antes do uso com clientes.** Há dois aceites:

| Aceite | Quando | Vinculado a |
| --- | --- | --- |
| `setup` | Ao agendar (passo 6/7) | Account ID e data programada. Mudar a data exige novo aceite |
| `execution` | Antes de cada exclusão (passos 12/13) | Hash exato do `plan.json`, válido por 24 h |

O aceite exige nome, e-mail, cargo, empresa, Account ID e a frase `EU ACEITO` (ou `I ACCEPT`). O comprovante é salvo em `acceptances/` como JSON e Markdown, com data/hora UTC, computador, usuário do sistema, versão do kit, hash do texto exibido e `record_sha256`. Ele é enviado por e-mail ao parceiro e ao atendimento, com cópia para o cliente e para quem aceitou. O hash detecta alterações acidentais; **não é assinatura digital**. Se o e-mail falhar, os arquivos ficam salvos para envio manual ou para `python tools/acceptance.py send ARQUIVO.json`.

`tools/cloud_session.py apply` recusa a exclusão sem um aceite de execução válido para a mesma conta e o mesmo plano. Rodar `cleanup.py apply` diretamente continua possível para uso avançado, mas não passa por esse controle; o fluxo suportado é o menu ou o `cloud_session.py`.

## Como executar

Extraia o ZIP e abra o terminal dentro da pasta `huawei_poc_cleanup`. Execute em uma máquina que permanecerá disponível durante toda a limpeza e tenha acesso HTTPS aos endpoints públicos Huawei Cloud. A execução pode durar bastante: há consultas a cada serviço em cada projeto, paginação e espera por operações assíncronas. Não execute dentro de uma ECS da própria conta que será excluída.

### 1. Instalação

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python cleanup.py selfcheck
```

No Windows, use Python 3.10+ e ative o ambiente com `.venv\Scripts\Activate.ps1`. Os comandos Python seguintes são os mesmos.

`selfcheck` confere operações, modelos de requisição, listas e identificadores contra os SDKs instalados. Não acessa a conta. As versões testadas estão fixadas em `requirements.txt`.

### 2. Escolha o tratamento das assinaturas

| Arquivo de exemplo | Comportamento em `apply` |
| --- | --- |
| `config.example.json` | Exclui alvos técnicos; apenas lista assinaturas. |
| `config.unsubscribe.example.json` | Também solicita cancelamento completo das assinaturas elegíveis, incluindo o período atual e renovações futuras. |

No primeiro teste mantenha `report` (ver `COMECE_AQUI.md`). Somente quando o objetivo for descomissionar a conta PoC, incluindo assinaturas que possam renovar, e depois de revisar um plano em `report`:

```bash
cp config.unsubscribe.example.json config.json
```

**`unsubscribe` é um cancelamento contratual destrutivo.** Pode liberar instâncias e dados, afetar descontos e gerar condições de reembolso/taxas conforme as regras do produto. O plano registra essa escolha; ela só é aplicada no comando `apply`. Se precisar apenas cancelar renovação automática, defina `"subscription_action": "disable_auto_renew"`. Desativar renovação não exclui o recurso nem encerra o período já contratado.

### 3. Credenciais locais

O `Account ID` é o identificador da **conta/domínio**, não o `Project ID`. Informe o Account ID em `HUAWEICLOUD_DOMAIN_ID` ou no campo `domain_id` do arquivo de configuração.

Em Bash, estes prompts evitam gravar AK/SK como valores literais no histórico:

```bash
read -r -p "Account ID da conta PoC: " HUAWEICLOUD_DOMAIN_ID
export HUAWEICLOUD_DOMAIN_ID
read -rs -p "Access Key: " CLOUD_SDK_AK
export CLOUD_SDK_AK
read -rs -p "Secret Key: " CLOUD_SDK_SK
export CLOUD_SDK_SK
```

Para credenciais temporárias, defina também `CLOUD_SDK_SECURITY_TOKEN`. Não inclua credenciais no código, no plano ou em mensagens. A chave precisa continuar válida até o fim da execução; expiração produz pendências, nunca confirmação de remoção.

Permissões necessárias: leitura de domínios/regiões/projetos no IAM; listagem no Config/RMS; listagens e ações específicas de cada adaptador de `coverage.csv`; operações OBS de listagem de buckets/objetos/versões/multipart, abortar uploads, excluir versões/objetos e excluir buckets; leitura de faturamento e assinaturas. Para `unsubscribe`, também a permissão de cancelamento de assinaturas; para `disable_auto_renew`, cancelamento de renovação. Autorizações regionais devem abranger os projetos PoC. O script não altera políticas IAM nem tenta contornar negativas, MFA, retenção ou proteção de exclusão.

### 4. Inventário e simulação

Interrompa pipelines, integrações e ferramentas externas que criam recursos ou escrevem dados. O script remove AS/CCE cobertos pelo catálogo, mas não consegue impedir um pipeline externo de criar novos recursos durante a execução.

```bash
python cleanup.py plan --config config.json --plan plan.json
```

Sem subcomando, o comportamento também é `plan`. Este comando **não altera recursos na nuvem**, mesmo quando `subscription_action` é `unsubscribe`. Ele grava:

- `plan.json`: conta, projetos, alvos, dados resumidos de OBS, modo de assinaturas e falhas de consulta;
- `reports/<execucao>/report.json`: inventário e conciliação com Config e faturamento;
- `reports/<execucao>/coverage.json`: catálogo e lacunas conhecidas;
- `reports/<execucao>/events.jsonl`: eventos sem AK/SK ou corpos completos de resposta.

Verifique especialmente `errors`, `resources`, `billing.subscriptions`, `reconciliation` e `known_coverage_gaps`. Ausência de permissão ou serviço indisponível não equivale a uma lista vazia. Endpoints não conhecidos pelo SDK também ficam como consulta não verificada. Corrija os acessos e, quando aplicável, use o endpoint publicado oficialmente em `endpoint_overrides`, por exemplo a chave `"ecs:sa-brazil-1"`; não invente o hostname.

A descoberta usa os projetos visíveis no IAM e associa os nomes às regiões. Projetos customizados sem região identificável ficam em `iam.unmapped_project`; mapeie-os em `extra_projects`:

```json
{
  "extra_projects": [
    {"project_id": "ID_REAL_RETORNADO_PELO_IAM", "region": "sa-brazil-1"}
  ]
}
```

Esse trecho deve ser incorporado ao arquivo de configuração existente. Um mapeamento não substitui permissões: o ID precisa ter sido retornado pelo IAM.

O plano vale por 24 horas por padrão. Mudanças no catálogo, conta ou configuração exigem um plano novo. O hash detecta edições acidentais; **não é assinatura criptográfica de autoria**. Proteja localmente código, configuração e plano contra alterações.

### 5. Exclusão

Depois de revisar o plano, o caminho suportado é o encerramento guiado (passo 13 do menu ou `python tools/cloud_session.py guided`), ou o passo 12. O comando do motor, para uso avançado, é:

```bash
python cleanup.py apply \
  --config config.json \
  --plan plan.json \
  --confirm-domain "$HUAWEICLOUD_DOMAIN_ID" \
  --acknowledge-data-loss
```

**Exclusões de bancos, discos, backups, logs e dados OBS são permanentes.** Não há criação automática de novos backups, pois eles também poderiam gerar cobranças. Preserve fora da conta somente os dados que você decidir guardar antes de executar a exclusão.

Por padrão, consultas não verificadas no plano impedem a execução. Se uma limpeza parcial for deliberadamente útil, existe `--allow-incomplete-inventory`; ela não converte falhas em sucesso e não ignora a verificação atual de controllers AS/CCE. Um controller não verificável ou novo desde o plano interrompe a execução antes das demais exclusões. Não use essa opção para concluir que a conta foi inteiramente limpa.

O script limita exclusões diretas aos IDs do plano. Cascatas das APIs podem excluir recursos filhos/associados. No OBS, autoriza o esvaziamento de todo o conteúdo dos buckets planejados no momento de `apply`, inclusive objetos/versões adicionados depois do plano. Buckets novos ficam para outro plano. Nenhum objeto é baixado/restaurado para excluí-lo.

### 6. Auditoria depois da execução

```bash
python cleanup.py audit --config config.json
```

A auditoria é somente leitura. Para alvos novos ou remanescentes, corrija o motivo, gere outro plano e execute novamente. Não execute duas limpezas concorrentes sobre a mesma conta. Uma solicitação aceita pela API não é confirmação de término: o script consulta novamente os serviços e registra operações que não desapareceram antes do timeout.

| Código de saída | Significado |
| --- | --- |
| `0` em `plan` | Plano gerado sem falhas de consulta; pode conter recursos ativos. |
| `0` em `apply`/`audit` | As consultas implementadas não encontraram recursos/pendências técnicas listadas. Não certifica cobertura universal ou ausência de cobrança. |
| `1` | Erro fatal de configuração, conta, plano ou execução inicial. |
| `2` | Consultas não verificadas, recursos, assinaturas ou falhas de execução pendentes. |

Config pode demorar a refletir exclusões. O faturamento consultado inclui o mês atual e o anterior, portanto contém também uso histórico. IDs não conciliados são pistas para investigação, não prova de consumo atual. Registros de cobrança não conciliados também mantêm o código de pendência `2`, mesmo quando podem ser históricos. Confira o **período de consumo** e o Resource ID no Billing Center; débitos lançados depois da exclusão podem corresponder a uso anterior.

## Cobertura e sequência de execução

| Grupo | Tratamento implementado |
| --- | --- |
| IAM | Valida a conta e descobre projetos/regiões. Preserva usuários, chaves, agências e a conta. |
| AS / CCE | Exclui grupos e clusters; espera os controllers desaparecerem antes das demais fases. CCE solicita cascata de volumes, rede e logs. Para CCE periódico, prepara os parâmetros antes de solicitar cancelamento BSS. |
| ECS | Exclui VMs e solicita exclusão dos volumes e IPs associados; EVS/EIP têm varredura própria. |
| Bancos | RDS, GaussDB for MySQL, GaussDB/openGauss, DDS, DWS e DDM conforme adaptadores específicos. Não executa SQL. |
| Cache / mensageria / busca | DCS, Kafka, RabbitMQ, RocketMQ e CSS. |
| ModelArts | Notebooks, treinamento da API nova, serviços da lista de inferência e pools. Solicita interrupção quando aplicável, depois exclusão. |
| Dados persistentes | CBR backups/cofres, snapshots EVS/DWS, volumes EVS, SFS Turbo, imagens privadas e backups manuais explicitamente listados no catálogo. RDS consulta backups por instância antes da fase de exclusão dos bancos. |
| Rede | NAT público e regras SNAT/DNAT, ELB com cascata, VPC endpoints, ER e anexos VPC, EIP e banda compartilhada, sub-redes, security groups e VPCs. Dependências não cobertas podem bloquear a exclusão. |
| Segurança | Tenta excluir instâncias CFW e workspaces SecMaster. Consulta cotas HSS para auditoria. Exclusão de workspace não cancela por si só uma licença SecMaster. |
| Logs e outros | Streams/grupos LTS, FunctionGraph, tópicos SMN e zonas DNS públicas/privadas. |
| OBS | Lista buckets da conta em todas as regiões retornadas; remove multipart incompletos, versões atuais e antigas, delete markers; exclui os buckets e verifica a lista novamente. |
| Assinaturas | Consulta BSS internacional; conforme configuração, apenas relata, cancela renovação ou solicita cancelamento completo dos recursos principais elegíveis. Filhos seguem as relações definidas no BSS. |
| Auditoria cruzada | Config/RMS + registros de cobrança do mês atual/anterior + lista de assinaturas. |

O catálogo não filtra somente recursos com status `ACTIVE`: recursos parados, sem associação e backups também podem custar. Não inclui todos os subtipos dos produtos citados. A lista exata de chamadas e filtros prevalece sobre o resumo acima.

O CCE usa `delete_obs=false`: buckets são esvaziados pelo tratamento OBS, que confirma o proprietário. Isso evita usar a referência de um volume Kubernetes para apagar um bucket de outra conta. A remoção de outros filhos pelo CCE/ELB segue a API do serviço e pode alcançar recursos que não eram uma linha independente do plano.

### Pontos que ainda exigem revisão específica

- CCI, CCE Autopilot, BMS, DeH, DSS e SFS clássico/3.0 fora do CCE.
- GaussDB NoSQL, backups MySQL do GaussDB, backups RDS de instâncias já excluídas, lixeiras e cópias entre regiões.
- Jobs legados, workflows, hyperclusters e APIs adicionais de inferência ModelArts.
- DLI, DRS, DataArts, MRS, ROMA, APIG, DIS, SWR, SMS e AOM.
- VPN, Direct Connect, Cloud Connect, global EIP, global accelerator e tipos de anexos ER além de VPC.
- WAF, DBSS, DEW, assinaturas/funcionalidades adicionais de segurança, serviços de Marketplace, suporte, reservas, savings plans e pacotes.
- Backups/cofres com retenção imutável, OBS com WORM/legal hold, sistemas de arquivos paralelos e recursos sob proteção de exclusão.
- Serviços não integrados ao Config, fora do catálogo, em outra estação ou ocultos por permissões IAM.
- Ainda não confirmados na documentação oficial (revise antes de um apply real): se o security group `default` pode ser excluído; se o filtro `owner` do IMS espera o Account ID ou o Project ID; e se recursos mantidos de propósito (IAM, chaves KMS padrão) impedem o `audit` de retornar 0.

Esses itens não são removidos de forma universal por esta versão. O arquivo `coverage.json` também os acompanha. Um inventário vazio no Config não demonstra que a conta inteira está vazia.

## Particularidades de cobrança

**Parar ECS não basta.** EVS, EIP, banda e certos tipos de instância podem continuar cobrando. Por isso o objetivo aqui é descomissionar e excluir.

**OBS:** o bucket só pode ser excluído quando não há objetos, versões, delete markers nem uploads incompletos. WORM/retention pode impedir a exclusão. Em classes com permanência mínima, excluir cedo não elimina a cobrança do período mínimo: Infrequent Access 30 dias, Archive 90 dias e Deep Archive 180 dias, conforme o produto/região. Requisições e uso anterior também podem ser faturados.

**HSS:** a documentação informa que a exclusão de ECS/nó CCE libera a cota HSS por uso e encerra sua cobrança; a cota anual/mensal fica ociosa e precisa de cancelamento. Hosts externos, WTP e serviços adicionais exigem revisão própria. O script não desabilita automaticamente a proteção de hosts externos à conta.

**Assinaturas:** nem todo produto admite cancelamento por API. Recursos com transação em andamento, condições comerciais ou contratação por outra estação podem exigir atendimento específico. Falhas ficam no relatório. Um `order_id` significa solicitação de cancelamento, não quitação nem reembolso garantido. Cancelar renovação automática, sozinho, não prova ausência de consumo após o vencimento.

## Testes e manutenção

```bash
python -m unittest discover -s tests -v
python cleanup.py selfcheck
python tools/check_local.py      # ambos, com rede bloqueada: 65 testes esperados
```

Os testes usam APIs e servidor SMTP simulados. Verificam paginação, identificação da conta, guarda de execução, integridade do plano, cascata CCE periódico antes do cancelamento, espera por exclusão assíncrona, IDs novos, falhas de consulta, limpeza OBS com mais de mil entradas, datas dos alertas, recuperação após máquina desligada, nova tentativa após falha de e-mail, registros de aceite e recusa do `apply` sem aceite. **Não houve teste integrado nem exclusão de recursos em uma conta Huawei Cloud real.**

Para ampliar a cobertura, adicione adaptadores explícitos em `catalog.py` usando operações dos SDKs oficiais, valide parâmetros e dependências na documentação, execute os testes e `selfcheck` e gere um plano novo. Não derive automaticamente um DELETE a partir do nome de um recurso RMS: IDs, escopos, contratos e dependências diferem entre serviços.

## Referências oficiais

- SDK Python Huawei Cloud: https://github.com/huaweicloud/huaweicloud-sdk-python-v3
- Encerramento de cobrança ECS: https://support.huaweicloud.com/intl/en-us/price-ecs/ecs_billing_9000.html
- Exclusão de bucket OBS e requisito de vazio: https://support.huaweicloud.com/intl/en-us/sdk-python-devg-obs/obs_22_0804.html
- Classes e permanência mínima OBS: https://support.huaweicloud.com/intl/en-us/price-obs/obs_42_0003.html
- WORM OBS: https://support.huaweicloud.com/intl/en-us/usermanual-obs/obs_03_0718.html
- Inventário de conta no Config: https://support.huaweicloud.com/intl/en-us/api-rms/rms_04_0104.html
- Limites de inventário Config: https://support.huaweicloud.com/intl/en-us/rms_faq/rms_08_0800.html
- Exclusão CCE: https://support.huaweicloud.com/intl/en-us/api-cce/cce_02_0241.html
- Exclusão ELB com cascata: https://support.huaweicloud.com/intl/en-us/api-elb/DeleteLoadBalancerCascade.html
- Backups RDS por instância: https://support.huaweicloud.com/intl/en-us/api-rds/rds_09_0005.html
- Backups DDS: https://support.huaweicloud.com/intl/en-us/api-dds/dds_api_0029.html
- Cotas HSS depois de excluir ECS/CCE: https://support.huaweicloud.com/intl/en-us/hss2.0_faq/hss_01_0745.html
- Assinaturas BSS internacional: https://support.huaweicloud.com/intl/zh-cn/api-oce/api_order_00021.html
- Cancelamento de assinatura BSS: https://support.huaweicloud.com/api-oce/api_order_00019.html
- Cancelamento de renovação: https://support.huaweicloud.com/intl/zh-cn/api-bpconsole/api_order_00023.html

## Alterações da versão 1.1.0

- Agendamento do encerramento com data programada, alertas por e-mail (SMTP com TLS) antes da data, no dia e depois dela, e tarefa diária do sistema (crontab ou Agendador de Tarefas).
- Termo de aceite (disclaimer) exibido no menu, com registro JSON/Markdown e envio ao parceiro e ao atendimento. Aceite de execução vinculado ao plano e exigido por `cloud_session.py apply`.
- Encerramento guiado (`cloud_session.py guided` / passo 13) com credenciais digitadas uma única vez.
- Menu, e-mails, aceite e documentação em português e inglês (`README.en.md`, `START_HERE.md`, `docs/*.en.md`).
- Nova dependência `tzdata` (fusos horários no Windows). Motor 1.1.0: planos anteriores precisam ser gerados novamente.

## Alterações da versão 1.0.2

Correções validadas contra a documentação embutida nos modelos dos SDKs oficiais (versão 3.1.225):

- ECS `ListServersDetails`: `offset` é número de página iniciando em 1, não deslocamento de registros. A 1.0.1 pedia a página 100 depois da primeira e omitia servidores além do 100º. Nova paginação `page`.
- CSS `ListClustersDetails`: `offset` começa em 1. Nova paginação `offset_from_1`.
- ModelArts `ListNotebooks` aceita `limit` somente 10, 20 ou 50; Kafka, RabbitMQ e RocketMQ aceitam no máximo 50. A 1.0.1 enviava 100, o que pode deixar essas consultas como não verificadas em todos os projetos e bloquear o apply. O catálogo agora declara esses limites.
- Novo `menu.py` e 9 testes adicionais. O catálogo mudou: planos da 1.0.1 precisam ser gerados novamente.

## Revisão documental Huawei e MaaS

Esta revisão 1.0.1 relaciona os adaptadores aos modelos e metadados HTTP dos SDKs oficiais em docs/OPERACOES_SDK_HUAWEI.csv/JSON. São 102 ocorrências de operações; o mapa não representa testes integrados.

MaaS possui APIs oficiais de consulta, desativação/exclusão de endpoints e consulta/exclusão de API keys. Os exemplos estão em postman/ e docs/MAAS_REFERENCIA_HUAWEI.md. Eles não foram integrados à execução automática de cleanup.py. As operações de endpoints documentadas indicam suporte em CN-Hong Kong. IAM token de gerenciamento não é API key de inferência.

Consulte docs/REFERENCIAS_HUAWEI.csv e docs/VALIDACAO_APIS_MAAS.json para fontes e nível de validação. Nenhuma chamada real ou inferência foi executada. Planos da versão 1.0.0 devem ser gerados novamente.
