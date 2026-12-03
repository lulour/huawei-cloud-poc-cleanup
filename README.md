# Huawei Cloud PoC Cleanup

Kit de encerramento de provas de conceito em uma conta exclusiva da Huawei Cloud pública. Versão 1.0.2, preparada em 03/12/2026.

## Baixar e testar

O arquivo [Huawei_Cloud_PoC_Kit_Documentado_v1_0_2.zip](Huawei_Cloud_PoC_Kit_Documentado_v1_0_2.zip) contém os 41 arquivos do projeto: código Python, catálogo de operações, dependências, configurações de exemplo, manuais, checklist, testes e exemplos Postman. Extraia o ZIP e comece por `huawei_poc_cleanup/COMECE_AQUI.md`.

O mesmo código-fonte também está versionado na pasta [huawei_poc_cleanup/](huawei_poc_cleanup/), para revisão pelo GitHub. O jeito mais simples de seguir os passos é o menu interativo:

```bash
cd huawei_poc_cleanup
python menu.py
```

O menu mostra os 11 passos (integridade, dependências, testes, exemplo, configuração, plano, revisão, apply, auditoria, relatório e MaaS), registra o status de cada um e exige confirmação reforçada antes da exclusão. Os PDFs/Word abaixo descrevem a 1.0.1; os comandos continuam válidos, e as mudanças da 1.0.2 estão no `README.md` do pacote. Os manuais abaixo também estão disponíveis separadamente para consulta no GitHub.

- [Manual de testes em PDF](Manual_Testes_Huawei_Cloud.pdf) e [Word](Manual_Testes_Huawei_Cloud.docx).
- [Referência MaaS em PDF](MaaS_Referencia_Huawei.pdf) e [Word](MaaS_Referencia_Huawei.docx).

## Escopo e validação

O motor possui 50 adaptadores de inventário; 49 têm ação automática, e cotas HSS são somente auditadas. OBS possui tratamento de objetos, versões, delete markers e multipart. Consulte a matriz de cobertura e as lacunas dentro do pacote.

Os 41 testes locais Python e 13 cenários simulados dos bloqueios Postman passaram. Nenhum teste acessou uma conta real ou realizou exclusões na nuvem.

MaaS possui cinco exemplos oficiais de gerenciamento em REST/Postman: listar, desativar e excluir endpoints; listar e excluir chaves. Esses exemplos são separados e **não integram o apply do cleanup.py**. As operações de endpoints consultadas são documentadas para CN-Hong Kong.

## Operação

Instale as dependências e execute as verificações locais conforme o manual. Depois gere o inventário somente de leitura, revise o plano e a cobertura e execute alterações apenas na conta PoC integralmente descartável. Exclusões de recursos e dados são permanentes. A cobertura não é universal e o pacote não certifica cobrança zero: confira serviços fora do catálogo, contratos e consumo no Billing Center.

Este é um material de apoio baseado na documentação e nos SDKs oficiais Huawei; não é uma publicação oficial da Huawei. As referências e níveis de validação constam no pacote. Não há credenciais ou inventário real de conta nesta distribuição.
