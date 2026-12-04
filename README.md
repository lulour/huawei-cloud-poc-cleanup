# Huawei Cloud PoC Cleanup

Kit de encerramento de provas de conceito em uma conta exclusiva da Huawei Cloud pública. Versão 1.1.0, preparada em 03/12/2026. ***English version below.***

## Baixar e testar

O arquivo [Huawei_Cloud_PoC_Kit_Documentado_v1_1_0.zip](Huawei_Cloud_PoC_Kit_Documentado_v1_1_0.zip) contém os 57 arquivos do projeto: código Python, catálogo de operações, dependências, configurações de exemplo, manuais, checklist, testes e exemplos Postman. O SHA-256 está em [ZIP_SHA256.txt](ZIP_SHA256.txt). Extraia o ZIP e comece por `huawei_poc_cleanup/COMECE_AQUI.md`.

O mesmo código-fonte também está versionado na pasta [huawei_poc_cleanup/](huawei_poc_cleanup/), para revisão pelo GitHub. O jeito mais simples de seguir os passos é o menu interativo:

```bash
cd huawei_poc_cleanup
python menu.py
```

O menu mostra 16 passos, registra o status de cada um e exige confirmação reforçada antes da exclusão. A tecla `i` alterna o idioma (português/inglês).

## Novidades da versão 1.1.0

- **Agendamento do encerramento:** na preparação da PoC, você define a data de execução (ex.: PoC de 30 dias terminando em 03/01/2027) e com quantos dias de antecedência os alertas devem ser enviados (ex.: 3 dias, ou seja, em 31/12/2026). Também define os destinatários (cliente, parceiro e atendimento) e o servidor SMTP. A senha do SMTP nunca fica no arquivo de agendamento.
- **Alertas por e-mail:** uma tarefa diária do sistema operacional (cron ou Agendador de Tarefas do Windows) envia o pré-aviso, o aviso do dia e lembretes de atraso. A exclusão **não é automática**: no dia, uma pessoa executa o encerramento guiado e informa as credenciais, que nunca são armazenadas. O computador precisa estar ligado para que os alertas saiam.
- **Termo de aceite (disclaimer):** o menu e o fluxo guiado mostram o termo. O cliente digita o nome, o e-mail e a frase de aceite. O aceite é salvo em JSON e Markdown, com hash SHA-256, na pasta `acceptances/` e enviado por e-mail ao parceiro e ao atendimento, com cópia para o cliente. O `apply` exige um aceite de execução vinculado ao plano revisado. O texto do termo é um modelo e deve ser revisado pelo jurídico antes do uso com clientes.
- **Documentação em inglês:** README.en.md, START_HERE.md, VALIDATION.md, docs/TEST_MANUAL.en.md, docs/MAAS_REFERENCE.en.md, docs/TEST_CHECKLIST.en.csv e o menu bilíngue. As mensagens do próprio motor (`cleanup.py`) continuam em português.

Os PDFs/Word abaixo descrevem a 1.0.1; os comandos continuam válidos, e as mudanças das versões 1.0.2 e 1.1.0 estão no `README.md` do pacote.

- [Manual de testes em PDF](Manual_Testes_Huawei_Cloud.pdf) e [Word](Manual_Testes_Huawei_Cloud.docx).
- [Referência MaaS em PDF](MaaS_Referencia_Huawei.pdf) e [Word](MaaS_Referencia_Huawei.docx).

## Escopo e validação

O motor possui 50 adaptadores de inventário; 49 têm ação automática, e cotas HSS são somente auditadas. OBS possui tratamento de objetos, versões, delete markers e multipart. Consulte a matriz de cobertura e as lacunas dentro do pacote.

Passaram os 65 testes locais Python (motor, ferramentas, menu, agendamento/e-mail e aceite) e os 13 cenários simulados dos bloqueios Postman. O envio de e-mail também foi exercitado contra um servidor SMTP local com TLS. Nenhum teste acessou uma conta real, realizou exclusões na nuvem ou enviou e-mail a provedores externos.

MaaS possui cinco exemplos oficiais de gerenciamento em REST/Postman: listar, desativar e excluir endpoints; listar e excluir chaves. Esses exemplos são separados e **não integram o apply do cleanup.py**. As operações de endpoints consultadas são documentadas para CN-Hong Kong.

## Operação

Instale as dependências e execute as verificações locais conforme o manual. Depois gere o inventário somente de leitura, revise o plano e a cobertura e execute alterações apenas na conta PoC integralmente descartável. Exclusões de recursos e dados são permanentes. A cobertura não é universal e o pacote não certifica cobrança zero: confira serviços fora do catálogo, contratos e consumo no Billing Center.

Este é um material de apoio baseado na documentação e nos SDKs oficiais Huawei; não é uma publicação oficial da Huawei. As referências e níveis de validação constam no pacote. Não há credenciais ou inventário real de conta nesta distribuição.

---

# English

Kit to tear down proofs of concept in a dedicated public Huawei Cloud account. Version 1.1.0, prepared on 2026-12-03.

## Download and test

[Huawei_Cloud_PoC_Kit_Documentado_v1_1_0.zip](Huawei_Cloud_PoC_Kit_Documentado_v1_1_0.zip) holds the 57 project files: Python code, operation catalog, dependencies, sample configurations, manuals, checklist, tests and Postman examples. Its SHA-256 is in [ZIP_SHA256.txt](ZIP_SHA256.txt). Extract it and start with `huawei_poc_cleanup/START_HERE.md`.

The same source is versioned in [huawei_poc_cleanup/](huawei_poc_cleanup/). The easiest way to follow the steps is the interactive menu:

```bash
cd huawei_poc_cleanup
python menu.py --lang en
```

## What is new in 1.1.0

- **Teardown scheduling:** set the execution date (e.g. a 30-day PoC ending on 2027-01-03), how many days before it to alert (e.g. 3 days, so 2026-12-31), the recipients (customer, partner, support) and the SMTP server. The SMTP password is never stored in the schedule file.
- **E-mail alerts:** a daily OS task (cron or Windows Task Scheduler) sends the advance notice, the due-date notice and overdue reminders. Deletion is **not automatic**: on the date, a person runs the guided teardown and types the credentials, which are never stored. The computer must be on for alerts to go out.
- **Acceptance statement (disclaimer):** the customer types name, e-mail and the acceptance phrase. The record is saved as JSON and Markdown with a SHA-256 hash in `acceptances/` and e-mailed to the partner and support, with the customer in copy. `apply` requires an execution acceptance bound to the reviewed plan. The statement is a template and must be reviewed by legal counsel before use with customers.
- **English documentation:** README.en.md, START_HERE.md, VALIDATION.md, docs/TEST_MANUAL.en.md, docs/MAAS_REFERENCE.en.md, docs/TEST_CHECKLIST.en.csv and the bilingual menu. The PDF/Word manuals and the engine's own messages remain in Portuguese.

## Scope and validation

50 inventory adapters (49 with automatic action; HSS quotas are audit-only). 65 local Python tests and 13 simulated Postman guard scenarios passed; e-mail sending was also exercised against a local TLS SMTP server. No test reached a real account, deleted cloud resources or sent e-mail to external providers. The five MaaS management examples are separate from `cleanup.py` apply. Coverage is not universal and the kit does not certify zero cost: check services outside the catalog, contracts and consumption in the Billing Center.

This is support material based on the official Huawei documentation and SDKs; it is not an official Huawei publication.
