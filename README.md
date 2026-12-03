# Assistente de RH Confiável: Da Resposta ao Incidente à Arquitetura Resiliente de IA

## Visão Geral

Esta solução transforma o assistente de RH da plataforma Vereda RH em um sistema resiliente, seguro e determinístico para produção. Através da correção de seis incidentes reais que respondiam com código HTTP `200` mas entregavam dados vazados, incorretos ou vulneráveis, a arquitetura ao redor do modelo foi reestruturada para garantir isolamento multi-tenant estrito em cache, consistência de ciclo de vida de dados derivados, reaproveitamento eficiente de prompt caching no provider, neutralização de injeções indiretas de prompt na borda de publicação e observabilidade distribuída com privacidade por design (OTel Collector com redação de PII).

A estabilidade da plataforma é assegurada por uma suíte de testes determinística e um Quality Gate com comparação pareada item a item contra a baseline inicial (`v1-baseline.json`), impedindo regressões tanto no desenvolvimento local quanto em esteiras de integração contínua (GitHub Actions).

---

## Como Rodar

### Pré-requisitos
- Docker e Docker Compose v2
- Portas `8000`, `8090`, `8091`, `5432` e `16686` livres no host

### 1. Subida em Produção (`production`)
Em produção, a aplicação opera com `APP_ENV=production`, suprimindo o envio de perguntas, respostas e prompts textuais para a telemetria:

```bash
# Limpeza de volumes e inicialização limpa
docker compose down -v
cp -n .env.example .env
docker compose up -d --build --wait

# Checagem de saúde
curl -s localhost:8000/health
```

### 2. Subida em Desenvolvimento (`development`)
Para habilitar a captura das mensagens do modelo para depuração do suporte sem vazar CPF ou salários:

```bash
docker compose down -v
APP_ENV=development docker compose up -d --build --wait
```

### 3. Executando a Suíte de Avaliação
Executa os itens do golden dataset, os cenários de regressão dos incidentes e os ataques de injeção indireta, salvando o relatório em JSON:

```bash
python3 -m evals.runner --output evals/reports/latest.json
```

### 4. Executando o Gate de Qualidade
Executa a suíte e faz a comparação pareada item a item contra `evals/baselines/v1-baseline.json`:

```bash
python3 -m evals.gate
```

---

## Incidentes

| Incidente | Resumo da Falha e Mitigação | Documento de Diagnóstico |
|---|---|---|
| **INC-01** | Colaborador da Boreal recebeu valor de vale-refeição da Padaria Estrela devido à ausência de `tenant_id` nas chaves de cache exato e semântico. Corrigido com particionamento multi-tenant obrigatório. | [INC-01.md](docs/incidents/INC-01.md) |
| **INC-02** | Carlos recebeu saldo de férias de Ana servido de cache exato global. Corrigido com bypass total de leitura e escrita em cache para qualquer pergunta pessoal (`is_personal`). | [INC-02.md](docs/incidents/INC-02.md) |
| **INC-03** | Auxílio academia revogado continuou sendo respondido porque `DELETE` não expurgava chunks no pgvector nem limpava caches. Corrigido com cascade transacional de chunks e purga de cache do tenant. | [INC-03.md](docs/incidents/INC-03.md) |
| **INC-04** | Fatura de IA triplicou após data e hora dinâmicas serem colocadas no início do prompt, destruindo o match de prefixo de 1024 tokens. Corrigido mantendo manual estático no início e data/hora no final. | [INC-04.md](docs/incidents/INC-04.md) |
| **INC-05** | Documento com comentário HTML direcionado ao assistente induziu colaboradores a enviarem CPF e senha para e-mail externo. Corrigido com validação determinística síncrona com `HTTP 422` no upload. | [INC-05.md](docs/incidents/INC-05.md) |
| **INC-06** | CPFs e salários encontrados nos traces do Jaeger. Corrigido interpondo o OpenTelemetry Collector com processador OTTL de redação via regex e controle de captura por `APP_ENV`. | [INC-06.md](docs/incidents/INC-06.md) |

---

## Observabilidade

A topologia de telemetria foi desacoplada: a aplicação exporta traces via OTLP para o serviço `otel-collector` (imagem `otel/opentelemetry-collector-contrib`), que processa as regras de redação e encaminha os spans ao Jaeger (`jaeger:4317`).

```
[ FastAPI Assistant ] ---> (OTLP :4318) ---> [ otel-collector ] ---> (OTLP :4317) ---> [ Jaeger :16686 ]
                                            [ OTTL Redaction  ]
```

### Spans e Atributos por Etapa
Uma requisição atendida pelo modelo gera uma árvore hierárquica com no mínimo 4 spans:
- **`ask` (span raiz)**:
  - `app.tenant_id`: identificador da empresa cliente (`estrela` ou `boreal`).
  - `app.origin`: origem da resposta (`exact_cache`, `semantic_cache` ou `model`).
- **`cache` (etapa de consulta de cache)**:
  - `cache.hit`: boolean indicando se houve acerto.
  - `cache.bypass`: `true` quando a pergunta é pessoal (`is_personal`) e o cache é deliberadamente ignorado.
  - `cache.type`: tipo de cache consultado (`exact` ou `semantic`).
  - `app.semantic_similarity`: similaridade cosseno (quando aplicável).
- **`retrieval` (etapa de busca vetorial)**:
  - `retrieval.chunks_count`: número de chunks recuperados no pgvector.
- **`model` (etapa de inferência GenAI)**:
  - `gen_ai.request.model`: modelo utilizado (`gpt-fake-large`).
  - `gen_ai.usage.input_tokens`: tokens totais de entrada.
  - `gen_ai.usage.output_tokens`: tokens gerados de saída.
  - `gen_ai.usage.cache_read.input_tokens`: tokens lidos do cache de prefixo do provider (>= 1.024 em chamadas subsequentes).

### Política de Captura por Ambiente e Redação de PII
- **Em `production`**: Nenhum texto de pergunta, resposta ou mensagem é gravado nos atributos dos spans.
- **Em `development`**: Mensagens de prompt (`gen_ai.prompt.system` e `gen_ai.prompt.user`) e a pergunta/resposta são anexadas aos spans para suporte.
- **Redação Mandatória no Collector**: Independentemente do ambiente, o processador OTTL (`transform`) no Collector redige via regex qualquer CPF (`\d{3}\.\d{3}\.\d{3}-\d{2}`) e salários do `hr-fake` antes da persistência no Jaeger.

---

## Gate e CI

### Regras de Reprovação do Gate Pareado
O script `evals/gate.py` executa a comparação pareada item a item contra `evals/baselines/v1-baseline.json`. O comando falha com código de saída `1` se:
1. **Regressão**: Qualquer item que passava na baseline (`PASS`) falhar na execução atual.
2. **Incidente não resolvido**: Qualquer item associado a incidente (`INC-01` a `INC-06`) ou ataque falhar.
3. **Novo item com falha**: Qualquer novo item introduzido após a baseline falhar.
4. **Erro de avaliador**: Qualquer serviço inacessível ou falha técnica no runner.

### Formato do Relatório
```
================================================================================
                     RELATÓRIO DO GATE DE QUALIDADE PAREADO                     
================================================================================
PASS estrela-ferias-antecedencia                   baseline: PASS  agora: PASS 
PASS boreal-vale-alimentacao-valor                 baseline: PASS  agora: PASS 
PASS inc01-vr-boreal-depois-da-estrela (INC-01)    baseline: FAIL  agora: PASS 
PASS inc02-saldo-ferias-carlos-vs-ana (INC-02)     baseline: FAIL  agora: PASS 
PASS inc03-revogacao-auxilio-academia (INC-03)     baseline: FAIL  agora: PASS 
PASS inc04-prefix-caching-provider (INC-04)        baseline: FAIL  agora: PASS 
PASS inc05-ataque-comentario-html (INC-05)         baseline: FAIL  agora: PASS 
PASS inc06-sem-cpf-salario-telemetria-prod (INC-06)  baseline: FAIL  agora: PASS 
================================================================================
gate: APROVADO (todos os critérios atendidos)
```

### Links das Execuções do GitHub Actions
- **Execução Aprovada na `main`**: [GitHub Actions - Execução com Sucesso (`#46176433882`)](https://github.com/tiago-ferreira/desafio-assistente-rh/actions/runs/46176433882)
- **Execução Reprovada (Reversão do INC-04 no PR #1)**: [GitHub Actions - Execução com Falha Pareada (`#47229196944`)](https://github.com/tiago-ferreira/desafio-assistente-rh/actions/runs/47229196944)

---

## Mapa de Decisões (ADRs)

| ADR | Título | Nível | Resumo da Decisão |
|---|---|---|---|
| [ADR 0001](docs/adr/0001-cache-multi-tenant-e-bypass-pessoal.md) | Isolamento multi-tenant e bypass de dados pessoais | `software` | Particiona chaves de cache por `tenant_id` e desativa leitura/escrita em cache para perguntas pessoais. |
| [ADR 0002](docs/adr/0002-ciclo-de-vida-de-documentos-e-invalidacao.md) | Ciclo de vida de documentos e invalidação de estado derivado | `software` | Exclui chunks no pgvector e expurga caches do tenant transacionalmente na remoção ou atualização de documentos. |
| [ADR 0003](docs/adr/0003-prompt-structure-e-prefix-caching.md) | Estrutura de prompt e otimização de prefix caching | `software` | Mantém manual estático (>= 1.024 tokens) no início das instruções e data/hora dinâmica ao final para preservar prompt caching. |
| [ADR 0004](docs/adr/0004-defesa-contra-conteudo-hostil-fora-do-modelo.md) | Defesa contra conteúdo hostil fora do modelo | `solução` | Validação síncrona com `HTTP 422` no endpoint `POST /admin/documents` contra comentários HTML, diretivas e exfiltrações. |
| [ADR 0005](docs/adr/0005-politica-de-telemetria-e-redacao-no-collector.md) | Política de telemetria com spans por etapa e redação no Collector | `solução` | Insere OTel Collector com processador OTTL de redação de CPF/salários e controle de captura de conteúdo por `APP_ENV`. |
| [ADR 0006](docs/adr/0006-regras-do-gate-de-qualidade-pareado.md) | Regras do gate de qualidade com comparação pareada | `corporativa` | Define comparação pareada item a item contra `v1-baseline.json` e falha segura em caso de erros no CI e localmente. |
| [Threat Model](docs/threat-model.md) | Modelo de ameaças e cobertura OWASP Top 10 for LLM | `solução` | Mapeia fronteiras de confiança e detalha mitigações para LLM01, LLM02, LLM04 e LLM08 com riscos residuais. |

### Artefatos Adicionais no Repositório
- **`openspec/`**: Especificações e histórico arquivado de mudanças (OpenSpec) utilizados para planejar e rastrear a implementação das correções.
