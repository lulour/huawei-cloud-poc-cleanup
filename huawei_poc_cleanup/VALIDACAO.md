# Validação do kit de testes - 03/12/2026

32 testes locais aprovados: 28 do motor de limpeza e 4 dos auxiliares. Selfcheck de 50 adaptadores aprovado. Conexões por socket bloqueadas no processo de teste; nenhuma credencial real utilizada.

Veja docs/evidencias_locais/local_validation.json e local_validation.log. A conferência local não substitui um teste integrado na conta e não certifica cobertura universal nem custo zero. A revisão 1.0.1 registra MaaS entre as lacunas e invalida planos de versões anteriores; nenhuma rotina automática MaaS foi acrescentada.

Nesta revisão: 102 ocorrências de operações dos adaptadores mapeadas aos metadados HTTP dos SDKs oficiais. Cinco operações MaaS conferidas na documentação e fornecidas como exemplos Postman separados. Treze cenários do bloqueio pre-request passaram em VM JavaScript com contexto Postman simulado; sem requisições reais.
