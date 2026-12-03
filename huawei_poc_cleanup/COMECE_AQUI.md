# Comece aqui

**Atalho recomendado:** execute `python menu.py` e escolha os passos no menu interativo (ex.: `1,3-4` para integridade, testes e exemplo). O menu mostra o status de cada passo, faz as pré-verificações do plano e exige confirmação reforçada antes do apply. A sequência manual abaixo continua válida.

1. Leia docs/Manual_Testes_Huawei_Cloud.pdf (ou a versão Word/Markdown).
2. Crie o ambiente Python e instale requirements.txt conforme seu sistema.
3. Execute `python tools/check_integrity.py` antes de alterar arquivos distribuídos.
4. Execute `python tools/check_local.py`: esperado 41 testes e selfcheck aprovados.
5. Pratique com `python tools/review_report.py examples/report_demo.json`.
6. Copie config.example.json para config.json e mantenha subscription_action=report no primeiro teste.
7. Gere somente inventário: `python tools/cloud_session.py plan`.
8. Revise o plano, as pendências e a matriz de cobertura antes de decidir sobre apply.

Os comandos python pressupõem o Python do ambiente virtual. Em Windows, é possível usar `.\.venv\Scripts\python.exe`; em Linux/macOS, `.venv/bin/python`.

O comando apply exclui recursos e dados da conta PoC. Não há filtro por tag ou por um único recurso. A versão não cobre universalmente todos os produtos Huawei Cloud. O motor não foi testado em uma conta real durante a preparação do kit.

## MaaS

Leia docs/MaaS_Referencia_Huawei.pdf e importe os arquivos de postman/ se quiser testar o gerenciamento MaaS. A coleção é separada do motor: não é chamada automaticamente por cleanup.py. Consultas são de leitura; alterações ficam bloqueadas por padrão.
