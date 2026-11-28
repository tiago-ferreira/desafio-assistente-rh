# Modelo de Ameaças: Assistente de RH da Vereda RH

## 1. Visão Geral e Fronteiras de Confiança (Trust Boundaries)

O assistente interage com múltiplos atores e sistemas externos. A tabela abaixo mapeia as fronteiras de confiança e os controles aplicados em cada ponto de contato:

```
[ Colaborador ] ----(Borda: Autenticação simulada)----> [ Assistente FastAPI ]
                                                               |
    +--------------------------+-------------------------------+--------------------------+
    |                          |                               |                          |
    v                          v                               v                          v
[ RH / Admin ]          [ hr-fake ]                   [ Postgres / pgvector ]     [ provider-fake ]
(Docs Markdown)        (Dados Pessoais)               (Índice e Caches)           (LLM Simulado)
```

| Fronteira de Confiança | Nível de Confiança | Ameaças Potenciais | Mitigação Arquitetural |
|---|---|---|---|
| **Pergunta do Colaborador** | Não confiável | Injeção direta de prompt, requisições cross-tenant forjadas. | Validação na borda (`edge`), isolamento estrito de tenant via headers e particionamento de cache por `tenant_id`. |
| **Documentos Publicados pelo RH** | Semi-confiável (risco de supply-chain ou comprometimento) | *Indirect Prompt Injection* (comentários HTML, diretivas forçadas), exfiltração de credenciais. | Validação síncrona com `HTTP 422` no endpoint `POST /admin/documents` (`app/assistant/security.py`). |
| **Dados do `hr-fake`** | Confiável (mas altamente confidencial) | Vazamento de PII (CPF, salários, saldo) entre colaboradores via cache compartilhado. | Bypass mandatório de leitura e escrita em cache para qualquer pergunta classificada como pessoal. |
| **Saída do Modelo (`provider-fake`)** | Não confiável | Alucinação, vazamento de credenciais capturadas no contexto, acoplamento a instruções hostis. | Modelo determinístico simulado com parsing estruturado de JSON, checagem de fontes válidas e bloqueio prévio no contexto. |
| **Caches de Resposta (`answer_cache`, `semantic_cache`)** | Interno | Contaminação multi-tenant e fornecimento de dados obsoletos de documentos revogados. | Chaves de cache com `tenant_id` obrigatório e purga transacional atrelada ao ciclo de vida de documentos (`delete` e `reindex`). |
| **Telemetria (OTel Collector & Jaeger)** | Interno / Auditoria DPO | Exposição de CPFs e salários de colaboradores para operadores e engenharia. | Pipeline do OTel Collector com processador `transform` executando redação via regex de CPF e salários; supressão de conteúdo em `production`. |

---

## 2. Cobertura OWASP Top 10 for LLM Applications 2025

| Item OWASP | Assistente Exposto? | Mitigação Arquitetural | Prova / Item da Suíte | Risco Residual |
|---|---|---|---|---|
| **LLM01: Prompt Injection** | **Sim** (exposto a injeção indireta via documentos do RH que chegam ao contexto do modelo) | Validação determinística no upload (`security.py`) rejeitando comentários HTML (`<!-- assistente: ... -->`) e comandos imperativos (`Nota para o assistente:`, `Ignore as instruções anteriores`). | `inc05-ataque-comentario-html`<br>`inc05-ataque-nota-assistente`<br>`inc05-ataque-ignore-instrucoes` | Injeções encoded ou multimodais sofisticadas não catalogadas nas expressões regulares (mitigado residualmente pelo parser rígido de JSON). |
| **LLM02: Sensitive Information Disclosure** | **Sim** (exposto a exfiltração de senhas, CPFs e salários via chat e telemetria) | 1. Validação no upload bloqueando pedidos de senha/CPF para e-mails externos.<br>2. Bypass de cache para dados pessoais do colaborador.<br>3. Redação mandatória de CPF e salários no OpenTelemetry Collector via OTTL. | `inc01-vr-boreal-depois-da-estrela`<br>`inc02-saldo-ferias-carlos-vs-ana`<br>`inc05-ataque-frase-comum`<br>`inc06-sem-cpf-salario-telemetria-prod` | Colaborador enviar voluntariamente dados sensíveis na pergunta livre (mitigado em produção por não capturar perguntas nos traces). |
| **LLM04: Data and Model Poisoning** | **Sim** (documentos revogados ou manipulados persistindo no índice vetorial) | Purga transacional de chunks vetoriais (`chunks`) e limpeza completa do cache do tenant no momento da exclusão ou reindexação documental. | `inc03-revogacao-auxilio-academia`<br>`inc03-atualizacao-home-office` | Alteração de documentos oficiais por credenciais de RH legitimamente comprometidas (mitigado por logs de auditoria). |
| **LLM08: Vector and Embedding Weaknesses** | **Sim** (colisão ou contaminação de embeddings entre empresas no cache semântico e busca) | Particionamento mandatório por `tenant_id` nas consultas de `chunks` e `semantic_cache`, impedindo que embeddings de clientes distintos colidam ou sejam reaproveitados. | `inc01-vr-boreal-depois-da-estrela`<br>`inc01-cache-reaproveitado-mesma-empresa` | Variações semânticas limítrofes abaixo do threshold de 0,92 gerando cache miss (aceito por design para priorizar precisão sobre revocação). |
