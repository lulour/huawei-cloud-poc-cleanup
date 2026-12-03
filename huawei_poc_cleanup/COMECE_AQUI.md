# Comece aqui

**Atalho recomendado:** execute `python menu.py` (ou `python menu.py --lang en`) e escolha os passos no menu. Sequência típica de uma PoC de 30 dias:

- **No início da PoC:** passos `1-5` (verificações e `config.json`), `6` (data de encerramento, alertas e e-mails), `7` (termo de aceite, enviado ao parceiro/atendimento) e `8` (agendador diário e e-mail de teste).
- **Durante a PoC:** os alertas chegam por e-mail na data configurada (ex.: 31/12/2026 para encerramento em 03/01/2027). O passo `9` mostra o status.
- **Na data programada:** passo `13`, o encerramento guiado (plano, revisão, novo aceite, exclusão e auditoria).

A sequência manual abaixo continua válida.

1. Leia docs/Manual_Testes_Huawei_Cloud.pdf (ou a versão Word/Markdown).
2. Crie o ambiente Python e instale requirements.txt conforme seu sistema.
3. Execute `python tools/check_integrity.py` antes de alterar arquivos distribuídos.
4. Execute `python tools/check_local.py`: esperado 65 testes e selfcheck aprovados.
5. Pratique com `python tools/review_report.py examples/report_demo.json`.
6. Copie config.example.json para config.json e mantenha subscription_action=report no primeiro teste.
7. Gere somente inventário: `python tools/cloud_session.py plan`.
8. Revise o plano, as pendências e a matriz de cobertura antes de decidir sobre apply.
9. Para agendar: copie schedule.example.json para schedule.json, ajuste datas/e-mails/SMTP, registre o aceite com `python tools/acceptance.py accept` e instale o agendador com `python tools/poc_schedule.py install`.
10. Na data programada: `python tools/cloud_session.py guided` (plano, revisão, aceite de execução, exclusão e auditoria).

Os comandos python pressupõem o Python do ambiente virtual. Em Windows, é possível usar `.\.venv\Scripts\python.exe`; em Linux/macOS, `.venv/bin/python`.

O comando apply exclui recursos e dados da conta PoC. Não há filtro por tag ou por um único recurso. A versão não cobre universalmente todos os produtos Huawei Cloud. O motor não foi testado em uma conta real durante a preparação do kit.

Versão em inglês: START_HERE.md.

## MaaS

Leia docs/MaaS_Referencia_Huawei.pdf e importe os arquivos de postman/ se quiser testar o gerenciamento MaaS. A coleção é separada do motor: não é chamada automaticamente por cleanup.py. Consultas são de leitura; alterações ficam bloqueadas por padrão.
