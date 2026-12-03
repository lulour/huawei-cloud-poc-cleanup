# Huawei Cloud: manual de testes

Kit de testes e operação do script de encerramento de PoCs

Preparado para Luciano Lourenço em 03/12/2026. Motor de limpeza: versão 1.1.0. Uso previsto: Huawei Cloud pública internacional, em uma conta exclusiva de PoC.

Comece pelos testes locais e pelo inventário de leitura. Execute a exclusão somente quando todos os recursos da conta puderem ser descartados. Este script atua nos projetos e regiões descobertos; ele não oferece um filtro por tag, nome ou único recurso.

## Sobre este documento

Este guia de apoio segue a organização de procedimentos e referências de API da documentação Huawei: descrição, restrições, pré-requisitos, procedimento, resultado esperado e verificação. As referências e o nível de validação estão em REFERENCIAS_HUAWEI.csv. Este material não é uma publicação oficial da Huawei.

As chamadas dos adaptadores foram relacionadas aos modelos e metadados HTTP dos SDKs oficiais, sem acesso à nuvem. As APIs MaaS foram conferidas em páginas oficiais e fornecidas em exemplos separados. Conferência documental não comprova disponibilidade, permissão ou execução real na conta.

## 1. O que este kit permite testar

O kit reúne o motor de limpeza, o catálogo de operações, dependências fixadas, exemplos de configuração, relatórios fictícios, testes automatizados e ferramentas auxiliares. A versão 1.1.0 acrescenta o agendamento do encerramento com alertas por e-mail, o termo de aceite e o encerramento guiado; a revisão 1.0.1 registra explicitamente a lacuna de MaaS. Os auxiliares facilitam a instalação, o teste e a leitura das evidências.

Há 50 adaptadores de inventário no catálogo: 49 possuem uma ação automática e o adaptador de cotas HSS é de auditoria. OBS e assinaturas possuem tratamento específico adicional. A cobertura exata está em coverage.csv e coverage.json. O pacote não cobre universalmente todos os produtos Huawei Cloud e não certifica custo zero.

| Etapa | Acessa a nuvem? | Altera recursos na nuvem? | Quando executar |
| --- | --- | --- | --- |
| Integridade, testes locais e exemplo fictício | Não | Não | Primeiro, sem credenciais |
| Agendamento, aceite e alertas por e-mail | Não (somente SMTP) | Não | No início da PoC |
| plan | Sim | Não | Para descobrir e revisar os alvos |
| apply / guiado | Sim | Sim | Somente na conta integralmente descartável, na data programada |
| audit | Sim | Não | Para verificar o que permaneceu |

O fluxo de trabalho é: verificar o pacote, instalar dependências, testar localmente, gerar plano, revisar, excluir e auditar. Preencha docs/CHECKLIST_TESTES.csv para registrar o resultado de cada etapa. Versão em inglês: docs/TEST_MANUAL.en.md.

## 2. Arquivos e requisitos

| Arquivo ou pasta | Finalidade |
| --- | --- |
| cleanup.py e catalog.py | Motor de limpeza e catálogo explícito de operações |
| requirements.txt | Versões das dependências usadas na validação |
| config.example.json | Configuração inicial, com assinaturas em modo report |
| config.unsubscribe.example.json | Exemplo que solicita cancelamento completo em apply |
| tools/check_integrity.py | Confere arquivos distribuídos contra SHA256SUMS.json |
| tools/check_local.py | Executa testes e selfcheck com conexões de rede bloqueadas |
| tools/cloud_session.py | Solicita credenciais ocultas e executa plan, apply ou audit |
| tools/review_report.py | Resume um JSON local sem acessar a nuvem |
| menu.py | Menu interativo (pt-BR/en) com os 16 passos deste manual, status e confirmações |
| schedule.example.json | Modelo de agendamento: datas, alertas, destinatários e SMTP |
| tools/poc_schedule.py | Controle de datas, alertas por e-mail e agendador diário do sistema |
| tools/acceptance.py | Exibição do termo, registro e envio do aceite |
| tools/notify.py e tools/i18n.py | Envio SMTP com TLS e textos em português/inglês |
| docs/DISCLAIMER.pt-BR.md e docs/DISCLAIMER.en.md | Termo de ciência e aceite (modelo para revisão jurídica) |
| tests/ | 31 testes do motor, 4 dos auxiliares, 10 do menu, 12 de agendamento e 8 de aceite |
| examples/ | Relatório fictício e explicação para praticar a leitura |
| docs/ | Manual, checklist, mapa de operações e evidências locais |
| postman/ | Coleção de 5 operações MaaS e ambiente sem credenciais |
| docs/OPERACOES_SDK_HUAWEI.csv | Método HTTP e URI de 102 ocorrências de operações dos adaptadores |
| coverage.csv e coverage.json | Matriz exata de cobertura e lacunas conhecidas |
| README.md e VALIDACAO.md | Referência técnica e resultado da validação |
| SHA256SUMS.json | Hashes de integridade dos arquivos distribuídos |

Use Python 3.10 ou superior. Os comandos deste manual devem ser executados na pasta que contém cleanup.py. A instalação precisa de acesso ao repositório de pacotes Python; plan, apply e audit precisam de HTTPS para os endpoints Huawei Cloud. Os testes locais não precisam de credenciais nem de acesso à nuvem depois da instalação.

Execute o programa no seu computador ou em uma máquina fora do conjunto que será excluído. Não use uma ECS que o próprio plano de limpeza pretende apagar. Mantenha o terminal aberto até a conclusão e não rode duas limpezas simultâneas na mesma conta.

## 3. Instalação no Windows e PowerShell

Extraia o ZIP. Abra o PowerShell na pasta huawei_poc_cleanup que contém cleanup.py. Confira o Python e crie o ambiente virtual:

```powershell
py -3 --version
py -3 -m venv .venv
.\.venv\Scripts\python.exe tools\check_integrity.py
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

É esperado que a verificação de integridade retorne passed=true. O ambiente virtual não precisa ser ativado: os exemplos usam diretamente seu executável. Isso também evita depender da política de execução de scripts PowerShell.

Depois da instalação:

```powershell
.\.venv\Scripts\python.exe tools\check_local.py
.\.venv\Scripts\python.exe tools\review_report.py examples\report_demo.json
Copy-Item config.example.json config.json
```

Se o comando py não existir, tente python --version. Com um Python 3.10+ disponível, substitua apenas os dois primeiros comandos por python --version e python -m venv .venv. Se nenhum existir, instale o Python antes de continuar.

## 4. Instalação no Linux ou macOS

Extraia o ZIP e entre na pasta huawei_poc_cleanup. Os exemplos também dispensam ativação do ambiente virtual:

```bash
python3 --version
python3 -m venv .venv
.venv/bin/python tools/check_integrity.py
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python tools/check_local.py
.venv/bin/python tools/review_report.py examples/report_demo.json
cp config.example.json config.json
```

Nas seções seguintes, os comandos com python pressupõem o executável do ambiente virtual. No Windows, use .\.venv\Scripts\python.exe; no Linux/macOS, use .venv/bin/python. Se preferir ativar o ambiente, então python pode ser utilizado diretamente.

## 5. Testes locais e resultados esperados

O comando tools/check_local.py bloqueia tentativas de conexão por socket no processo de teste e remove as variáveis de credenciais usadas pelo motor durante essa execução. Os testes de sessão de nuvem simulam o processo filho; eles não chamam a Huawei Cloud.

O resultado esperado desta versão é:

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

O programa grava local_validation.json e local_validation.log em uma nova pasta reports/offline_<data>. O kit inclui a evidência da validação realizada na preparação, em docs/evidencias_locais. Execute novamente no seu computador para produzir a sua própria evidência.

A conferência selfcheck valida operações, modelos e caminhos de resposta declarados nos SDKs. Ela não demonstra que a API está disponível na sua região nem que sua credencial tem permissão. Os testes simulados também não substituem um teste integrado na conta.

Para executar as verificações separadamente:

```bash
python cleanup.py selfcheck
python -m unittest discover -s tests -v
python cleanup.py --help
```

O exemplo fictício contém 3 recursos, sendo um ECS, um volume EVS e um bucket OBS. Há 1 consulta de CFW sem verificação e zero_cost_certified=false. Ele não representa sua conta, não contém credenciais e não é um plano aceito para exclusão.

## 6. Configuração, identidade e permissões

Para o primeiro teste, mantenha subscription_action=report no config.json. Isso lista assinaturas sem cancelá-las; em apply, os recursos técnicos continuam sujeitos a exclusão.

| Campo | Uso e valor inicial |
| --- | --- |
| domain_id | Account ID da conta PoC. Pode ficar vazio ao usar cloud_session.py |
| subscription_action | report, disable_auto_renew ou unsubscribe; comece com report |
| page_size | 100 registros por página, dentro do limite aceito pelo motor |
| phase_timeout_seconds | 900 segundos como referência de espera por fase |
| poll_seconds | 15 segundos entre verificações de uma fase |
| plan_max_age_hours | 24 horas de validade do plano |
| extra_projects | Mapeamentos de projetos customizados sem região reconhecida |
| endpoint_overrides | Endpoints publicados oficialmente para ajustes de região/serviço |

O Account ID identifica a conta/domínio. Ele não é o Project ID nem o Enterprise Project ID. O auxiliar cloud_session.py pede esse identificador, AK, SK e, se aplicável, Security Token. As chaves são digitadas de forma oculta em um terminal interativo. Não execute os prompts em um notebook ou terminal que não ofereça entrada oculta.

As credenciais são passadas ao processo filho por variáveis de ambiente e não são salvas pelo auxiliar. Elas ainda precisam ser protegidas enquanto o processo estiver ativo. Se você não usa credenciais temporárias, pressione Enter no prompt de Security Token. Uma credencial temporária deve continuar válida até a conclusão.

A credencial de inventário precisa consultar domínios, projetos e regiões IAM, recursos Config/RMS, APIs de listagem do catálogo, buckets e conteúdo OBS e dados de faturamento/assinaturas. A exclusão precisa também das ações específicas de cada serviço. O mapa de operações em docs/PERMISSOES_E_OPERACOES.md ajuda a revisar esse escopo, mas não é uma política IAM pronta: nome de operação SDK e ação IAM são conceitos diferentes.

Uma negativa 401/403, falta de endpoint ou recurso oculto por autorização deve ser tratada como consulta não verificada. O script não amplia permissões, não desativa MFA e não contorna proteção de exclusão ou retenção. O escopo é o que a credencial consegue consultar; a descoberta não prova acesso a toda a conta.

Para um projeto customizado, incorpore este formato ao config.json, usando os valores reais retornados pelo IAM:

```json
{
  "extra_projects": [
    {"project_id": "ID_REAL_DO_PROJETO", "region": "sa-brazil-1"}
  ]
}
```

Esse trecho não substitui o arquivo completo. Alterar configuração, catálogo ou conta exige gerar um plano novo.

## 7. Primeiro teste na conta: somente inventário

Interrompa pipelines e ferramentas externas que criam recursos ou escrevem nos buckets. Verifique que a conta é a PoC correta. O comando seguinte consulta a nuvem e grava arquivos locais; não envia exclusões nem cancelamentos:

```bash
python tools/cloud_session.py plan --config config.json --plan plan.json
```

Digite Account ID, AK e SK no terminal. O auxiliar pede essas informações novamente em cada sessão; ele não mantém um arquivo de credenciais.

O inventário consulta cada adaptador em cada projeto e pagina os resultados. Buckets grandes podem exigir muitas listagens. É possível passar bastante tempo sem nova linha no terminal. O tempo total pode ultrapassar o timeout de uma única fase, pois há várias APIs, páginas, regiões e fases.

Depois da conclusão, leia o plano:

```bash
python tools/review_report.py plan.json
```

| Campo do plano ou relatório | O que verificar |
| --- | --- |
| domain_id e scopes | Conta, projetos e regiões esperados |
| resources | Todos os IDs e ações que você aceita executar |
| errors e checks | Consultas sem confirmação, inclusive de serviços sem uso aparente |
| stats dos buckets | Versões, delete markers, bytes das versões e multipart incompletos |
| billing.subscriptions | Produtos contratados e tratamento escolhido |
| reconciliation | IDs do Config/faturamento que não foram conciliados |
| known_coverage_gaps | Serviços/tipos que precisam de revisão específica |

Não edite plan.json para remover alvos. O hash deve rejeitar edições. Esta versão não permite testar apenas uma VM dentro de uma conta compartilhada. Para um teste destrutivo pequeno, use uma conta PoC integralmente descartável que já contenha somente os recursos do ensaio.

## 8. Exclusão integrada na conta descartável

Exclusões de dados e recursos são permanentes. O teste integrado precisa ter seu conjunto esperado documentado antes da execução, incluindo dados, discos, backups, rede, logs e buckets. O motor não cria novos backups automaticamente.

Confirme que o plano foi gerado com a mesma configuração, está dentro da validade e não contém consultas sem verificação. Confira também as lacunas fora do catálogo. O caminho recomendado é o encerramento guiado (seção 18). Para executar a exclusão passo a passo, registre o aceite de execução (seção 17) e depois execute, substituindo SEU_ACCOUNT_ID pelo identificador real, sem aspas angulares:

```bash
python tools/acceptance.py accept --kind execution --plan plan.json
python tools/cloud_session.py apply --config config.json --plan plan.json --confirm-domain SEU_ACCOUNT_ID --acknowledge-data-loss
```

Cada linha acima é um único comando, mesmo se aparecer quebrada visualmente no documento. O auxiliar exige os dois argumentos destrutivos e um aceite de execução válido para a mesma conta e o mesmo plano antes de solicitar credenciais e compara o Account ID digitado ao argumento. O motor repete suas próprias validações de identidade e plano.

Antes das exclusões, o motor verifica os controllers AS/CCE. Controller novo ou consulta não confirmada interrompe a execução. CCE periódico recebe a preparação de cascata antes de um eventual cancelamento BSS. Grupos e clusters devem desaparecer antes das fases dependentes.

Uma resposta de API aceita não basta. O evento delete_requested significa solicitação enviada; absence_confirmed significa que a listagem direta posterior não encontrou o alvo planejado. Falhas de outras fases podem permitir a continuação dos demais alvos e ficam no relatório. A falha da fase de controllers interrompe a sequência.

Se o processo for interrompido, as exclusões já realizadas não são desfeitas. Não há rollback de dados. Confira operações em andamento, execute audit e gere um novo plano para o que restar. Não dispare repetidamente o mesmo apply enquanto uma exclusão ou cancelamento estiver em andamento.

Existe a opção --allow-incomplete-inventory para uma limpeza parcial deliberada. Ela não é recomendada no primeiro teste e não torna a cobertura completa. Também não ignora a verificação atual dos controllers AS/CCE.

## 9. Cenários de OBS e assinaturas

### OBS

O motor tenta abortar uploads multipart pendentes, excluir versões atuais e históricas e remover delete markers antes de excluir o bucket. Ele verifica depois a lista de buckets da conta. A limpeza não baixa nem restaura objetos para removê-los. A exigência de bucket vazio está descrita na [documentação OBS](https://support.huaweicloud.com/intl/en-us/sdk-python-devg-obs/obs_22_0804.html).

Para um ensaio integrado, escolha um bucket descartável da própria conta que já tenha objetos. Se houver versionamento e uploads incompletos, confira os contadores no plano e verifique a remoção após apply. A suíte local já exercita 1.200 versões, 7 delete markers e 1.005 uploads multipart com respostas simuladas.

O escopo do bucket planejado inclui todo o conteúdo no momento de apply, inclusive objetos escritos depois de plan. Buckets novos ficam para outro plano. WORM, retenção, legal hold ou proteção podem impedir a exclusão e devem aparecer como pendência. Esses bloqueios não são contornados.

### Assinaturas

| Modo no config.json | Efeito sobre assinaturas em apply |
| --- | --- |
| report | Apenas registra contratos; não os cancela |
| disable_auto_renew | Solicita cancelamento da renovação automática |
| unsubscribe | Solicita cancelamento completo elegível, incluindo uso atual e renovação |

O modo unsubscribe pode liberar recursos e dados e está sujeito às regras de reembolso, taxas e elegibilidade do produto. Teste-o somente quando o cancelamento contratual também fizer parte do objetivo. Para selecionar o exemplo completo, copie config.unsubscribe.example.json sobre config.json antes de gerar um novo plano.

O retorno order_id comprova uma solicitação, não a conclusão do cancelamento nem um reembolso garantido. Confira o pedido no Billing Center. A ação sobre recursos principais pode afetar filhos associados segundo o BSS. Produtos não elegíveis ou com transação pendente permanecem como falhas/revisão.

## 10. Auditoria, códigos de saída e critérios de aceite

Depois da exclusão:

```bash
python tools/cloud_session.py audit --config config.json
```

Abra o report.json da pasta de execução indicada no evento finished. Para resumir um relatório real, informe o caminho exato desse arquivo ao tools/review_report.py.

| Código | Como interpretar |
| --- | --- |
| 0 em plan | Plano gerado sem falhas de consulta. Pode conter recursos ativos |
| 0 em apply/audit | As consultas implementadas não encontraram pendências listadas; não é certificação universal |
| 1 no motor | Erro fatal, por exemplo configuração, identidade ou plano inválido |
| 2 no motor | Consultas, recursos, assinaturas, conciliação ou execução com pendências |
| 2 no auxiliar | Também pode significar uso inválido ou aceite de execução ausente, antes de acessar a nuvem |

No PowerShell, consulte $LASTEXITCODE imediatamente após o comando. No Bash, consulte echo $? antes de executar outro comando.

Considere o teste local aprovado quando houver 65 testes aprovados, selfcheck=0 e integridade válida antes de alterações locais. Considere o teste integrado tecnicamente encerrado quando cada alvo esperado tiver ausência confirmada ou uma pendência justificada, sem confundir itens pendentes com aprovação de limpeza total.

Para encerrar a conta PoC quanto a custo, revise também os serviços fora do catálogo, contratos e consumo por período no Billing Center. O Config pode atualizar com atraso; a conciliação de cobrança inclui mês atual e anterior e pode conter registros históricos. Essa revisão deve distinguir lançamento posterior de consumo novo.

Parar ECS pode manter custos de discos, IPs e banda; consulte a [documentação de encerramento de cobrança ECS](https://support.huaweicloud.com/intl/en-us/price-ecs/ecs_billing_9000.html). A exclusão de OBS também não elimina uso anterior ou condições de permanência mínima previstas na [cobrança de armazenamento OBS](https://support.huaweicloud.com/intl/en-us/price-obs/obs_42_0003.html).

## 11. Evidências produzidas

| Caminho | Conteúdo |
| --- | --- |
| plan.json | Plano real gerado por você, com integridade e validade |
| reports/offline_<data>/local_validation.json | Resultado resumido dos testes locais |
| reports/offline_<data>/local_validation.log | Saída detalhada dos testes e selfcheck |
| reports/<data>/report.json | Inventário, consultas não verificadas, conciliação e falhas |
| reports/<data>/coverage.json | Catálogo e lacunas da versão em execução |
| reports/<data>/events.jsonl | Uma linha JSON por evento operacional |
| reports/schedule_events.jsonl | Avisos enviados ou com falha e encerramento marcado como concluído |
| reports/acceptance_delivery.jsonl | Situação do envio de cada comprovante de aceite |
| acceptances/*.json e *.md | Comprovantes de aceite (agendamento e execução) |
| docs/CHECKLIST_TESTES.csv | Registro manual de resultado, evidência e situação por cenário |

Não há relatório real da sua conta dentro do kit: os únicos relatórios distribuídos são exemplos fictícios e evidências de testes locais. Os relatórios reais e os comprovantes de aceite podem conter Account ID, Resource IDs, nomes, regiões e dados pessoais (nome, e-mail). Revise esses dados antes de compartilhar e nunca acrescente AK/SK, Security Token ou a senha SMTP às evidências.

## 12. Diagnóstico e retomada

| Sintoma | Ação |
| --- | --- |
| ModuleNotFoundError | Instale requirements.txt com o mesmo Python usado para executar |
| passed=false em integridade | Compare o arquivo apontado com o pacote original; config.json, schedule.json, acceptances/ e secrets/ não fazem parte do manifesto |
| Sem entrada oculta de senha | Use um terminal interativo local; não informe segredo em comando literal |
| Account ID diferente/não autorizado | Confira conta, credencial e diferença entre Account ID e Project ID |
| HTTP 401/403 ou token expirado | Corrija autorização/validade e gere outro plano; não trate como recurso ausente |
| Região não mapeada | Corrija extra_projects usando o projeto retornado pelo IAM |
| Endpoint/serviço não disponível | Confira cobertura da região e endpoint oficial; não invente hostname |
| Plano vencido/alterado | Gere outro plano sem editar o JSON existente |
| Controller novo ou não verificável | Refaça inventário e resolva acesso antes de excluir dependências |
| Timeout de exclusão | Confira job no serviço; audite antes de decidir por nova tentativa |
| Falha parcial de OBS | Confira WORM, retenção, permissões e conteúdo remanescente |
| Cancelamento BSS recusado | Confira contrato, elegibilidade e transações em andamento |
| Código 2 com tudo aparentemente apagado | Examine errors, RMS, billing.subscriptions, conciliação histórica e falhas registradas |
| apply recusado por falta de aceite | Registre o aceite de execução do plano atual (menu, passo 12/13, ou acceptance.py accept --kind execution) |
| E-mail de alerta não recebido | Confira reports/schedule_events.jsonl, rode poc_schedule.py test-email e verifique host, porta, segurança, remetente e senha |
| Fuso horário não encontrado (Windows) | Instale novamente o requirements.txt (pacote tzdata) |

Se ajustar código, catálogo ou configuração, execute os testes pertinentes e gere um plano novo. Mudanças nos arquivos distribuídos também alteram seus hashes: preserve o ZIP original para comparar com a cópia modificada.

## 13. Limites de cobertura que precisam de revisão

A matriz coverage.csv é a referência de operações implementadas. Não interprete o nome de um produto na matriz como suporte a todos os seus subtipos e modalidades comerciais.

Há lacunas conhecidas para CCI/CCE Autopilot; BMS/DeH/DSS; SFS fora dos tipos cobertos; GaussDB NoSQL e certas famílias de backups; lixeiras e cópias entre regiões; APIs adicionais ModelArts; DLI, DRS, DataArts, MRS, ROMA, APIG e outros serviços de dados; VPN, Direct Connect, Cloud Connect e rede global; anexos ER além de VPC; WAF, DBSS, DEW e produtos adicionais de segurança; Marketplace, suporte, reservas e pacotes.

Cotas HSS são consultadas para auditoria; hosts externos não têm a proteção desabilitada por esse script. Excluir um workspace SecMaster não cancela automaticamente uma licença. Controles IAM, credenciais e a própria conta são preservados. Proteções de exclusão e retenção imutável podem deixar recursos pendentes.

A conclusão correta desta versão é sobre as consultas e ações realizadas. Para cobertura integral da conta concreta, concilie o inventário, as permissões e os serviços fora do catálogo antes de afirmar que não haverá novo consumo.

## 14. Referências do pacote

O README.md contém o detalhamento técnico e as referências oficiais de ECS, OBS, Config, CCE, ELB, bancos, HSS e Billing Center. O catálogo foi conferido com os modelos dos [SDKs oficiais Huawei Cloud para Python](https://github.com/huaweicloud/huaweicloud-sdk-python-v3).

Este manual foi preparado a partir do código distribuído e das verificações locais. A evidência de teste não inclui acesso à sua conta Huawei Cloud. Nenhuma exclusão real ou cancelamento de contrato foi executado durante a preparação do kit.

## 15. MaaS: consulta e exemplos oficiais

A referência docs/MAAS_REFERENCIA_HUAWEI.md e suas versões PDF/Word descrevem cinco APIs oficiais: consulta, desativação e exclusão de endpoints, além de consulta e exclusão de chaves. A coleção Postman está em postman/. Os exemplos adotam autenticação IAM e os contratos REST publicados, sem chamadas de inferência.

As páginas de operações de endpoints consultadas restringem suporte a CN-Hong Kong. MaaS não está integrado ao apply do motor: a mera presença dos adaptadores ModelArts não demonstra limpeza do MaaS. Consulte o relatório de validação documental e o inventário real antes de concluir o encerramento da PoC.

A versão do motor é 1.1.0; gere planos novos com esta versão (planos anteriores são recusados). Nenhuma chamada MaaS foi enviada durante a preparação.

## 16. Agendamento do encerramento e alertas por e-mail

### Descrição

O agendamento registra a data de encerramento da PoC e envia avisos por e-mail ao cliente, ao parceiro e ao time de atendimento. Exemplo: PoC de 30 dias com encerramento em 03/01/2027 e aviso 3 dias antes, em 31/12/2026. O agendador não exclui recursos: a exclusão exige credenciais, que o kit não grava, e é feita por um responsável no passo 13 do menu.

### Pré-requisitos

- Servidor SMTP com TLS (STARTTLS na porta 587 ou SSL na porta 465) e, se houver login, uma senha de app.
- E-mails de pelo menos um contato do cliente e de um contato do parceiro ou do atendimento.
- Uma máquina que fique ligada no horário diário configurado. Se ela estiver desligada, o aviso pendente é enviado no próximo disparo ou ao abrir o menu.

### Procedimento

1. No menu, execute o passo 6 e informe idioma, fuso horário, empresa, Account ID, início da PoC, data de encerramento, dias de aviso, lembrete após a data, horário diário, destinatários e dados do SMTP.
2. Se o SMTP exigir login, informe a senha. Ela é gravada somente em `secrets/smtp_password` (permissão 0600), ou pode ser fornecida pela variável `POC_SMTP_PASSWORD`.
3. Ao final, o menu oferece o termo de aceite (seção 17).
4. Execute o passo 8, opção 3, para enviar um e-mail de teste, e a opção 4 para ver o conteúdo do próximo alerta sem enviá-lo.
5. Execute o passo 8, opção 1, para instalar a tarefa diária (crontab no Linux/macOS, Agendador de Tarefas no Windows).

### Resultado esperado

| Data (exemplo) | Aviso |
| --- | --- |
| Até 30/12/2026 | Nenhum |
| 31/12/2026 | Alerta "Encerramento em 3 dia(s)" |
| 03/01/2027 | "Encerramento programado para HOJE" |
| 04/01/2027 em diante | "ATRASADO", a cada `overdue_reminder_days` dias, até marcar como concluído |

Cada aviso é enviado uma única vez. Uma falha de envio fica registrada em `reports/schedule_events.jsonl` e é repetida na execução seguinte. Para conferir sem esperar a data:

```bash
python tools/poc_schedule.py tick --dry-run --today 2026-12-31
python tools/poc_schedule.py status
```

Depois do encerramento, marque-o como concluído no passo 9 ou no final do passo 13, e remova a tarefa diária no passo 8, opção 2.

## 17. Termo de aceite (disclaimer)

### Descrição

O termo está em `docs/DISCLAIMER.pt-BR.md` e `docs/DISCLAIMER.en.md`. Ele é um modelo: revise-o com o jurídico do parceiro antes de usá-lo com clientes. O menu exibe um aviso ao abrir e oferece o termo completo quando não há aceite registrado para o agendamento.

| Tipo | Quando | Validade |
| --- | --- | --- |
| Aceite de agendamento (`setup`) | Passo 6 ou 7 | Para o Account ID e a data programada. Mudar a data exige novo aceite |
| Aceite de execução (`execution`) | Passos 12 e 13, imediatamente antes da exclusão | Para o hash exato do `plan.json`, por 24 horas |

### Procedimento e resultado esperado

1. Leia o termo exibido e o contexto (empresa, conta, datas, modo de assinaturas e, na execução, o plano).
2. Informe nome, e-mail, cargo, empresa e Account ID e digite `EU ACEITO` (em inglês, `I ACCEPT`). Qualquer outra frase cancela sem registrar.
3. Confira os arquivos `acceptances/aceite_<tipo>_<conta>_<data>.json` e `.md`.
4. Confira o e-mail enviado ao parceiro e ao atendimento, com cópia para o cliente e para quem aceitou, com os dois arquivos anexados.

O registro contém data/hora UTC, computador, usuário do sistema, versão do kit, hash do termo exibido e `record_sha256`. `python tools/acceptance.py verify ARQUIVO.json` detecta alterações; o hash não é uma assinatura digital. Se o e-mail falhar, reenvie com `python tools/acceptance.py send ARQUIVO.json` ou encaminhe os arquivos manualmente.

Sem um aceite de execução válido para a mesma conta e o mesmo plano, `tools/cloud_session.py apply` recusa a execução antes de pedir credenciais.

## 18. Encerramento guiado na data programada

O passo 13 (ou `python tools/cloud_session.py guided`) pede Account ID, AK e SK uma única vez e executa, na mesma sessão: plano somente leitura, resumo para revisão, confirmação de limpeza parcial se houver consultas não verificadas, confirmação de antecipação se a data ainda não chegou, aceite de execução, apply e auditoria. No final, ele pergunta se o agendamento deve ser marcado como concluído, o que interrompe os lembretes. As credenciais não são gravadas.
