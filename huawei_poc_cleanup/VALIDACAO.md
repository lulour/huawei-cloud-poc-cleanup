# Validação do kit de testes - 03/12/2026

65 testes locais aprovados: 31 do motor de limpeza, 4 dos auxiliares, 10 do menu, 12 de agendamento/e-mail e 8 do termo de aceite (versão 1.1.0). Selfcheck de 50 adaptadores aprovado. Conexões por socket bloqueadas no processo de teste; nenhuma credencial real utilizada.

Veja docs/evidencias_locais/local_validation.json e local_validation.log. A conferência local não substitui um teste integrado na conta e não certifica cobertura universal nem custo zero. A revisão 1.0.1 registra MaaS entre as lacunas e invalida planos de versões anteriores; nenhuma rotina automática MaaS foi acrescentada.

Nesta revisão: 102 ocorrências de operações dos adaptadores mapeadas aos metadados HTTP dos SDKs oficiais. Cinco operações MaaS conferidas na documentação e fornecidas como exemplos Postman separados. Treze cenários do bloqueio pre-request passaram em VM JavaScript com contexto Postman simulado; sem requisições reais.

Versão 1.1.0: além dos testes com servidor SMTP simulado, o envio foi exercitado contra um servidor SMTP local real com TLS implícito e login: e-mail de teste, alerta de 31/12/2026 para a data 03/01/2027, aviso do dia, lembrete de atraso, recusa de senha errada com nova tentativa e envio do comprovante de aceite com os anexos JSON/Markdown. Não houve envio para provedores externos de e-mail nem instalação real de crontab/Agendador de Tarefas.
