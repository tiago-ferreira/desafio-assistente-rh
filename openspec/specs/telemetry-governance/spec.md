# telemetry-governance Specification

## Purpose

Padronizar a observabilidade distribuída com spans granulares por etapa de RAG, convenções semânticas GenAI e redação mandatória de dados sensíveis via OpenTelemetry Collector.

## Requirements

### Requirement: Spans granulares por etapa do fluxo de resposta
O sistema DEVE gerar spans dedicados para cada etapa do fluxo de atendimento (`cache`, `retrieval`, `model`) com atributos estruturados de rastreabilidade.

#### Scenario: Atributos no span raiz e na chamada ao modelo
- **WHEN** Uma requisição chega ao assistente e é respondida pelo modelo
- **THEN** O span raiz contém `app.tenant_id` e `app.origin`
- **AND** O span da chamada ao modelo contém `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` e `gen_ai.usage.cache_read.input_tokens`

### Requirement: Redação mandatória de CPF e valores salariais
O pipeline de telemetria DEVE remover ou mascarar CPFs e valores salariais antes de persistir os traces no backend Jaeger.

#### Scenario: Rastreamento sem vazamento de dados sensíveis
- **WHEN** Requisições com perguntas pessoais e consultas a colaboradores são processadas
- **THEN** Consultas aos traces no Jaeger por regex de CPF ou valores exatos de salário retornam zero ocorrências

### Requirement: Política de captura de conteúdo controlada por ambiente
O sistema DEVE omitir dados de prompts e respostas em ambiente de produção e permitir mensagens de depuração em ambiente de desenvolvimento.

#### Scenario: Ausência de texto de pergunta em produção
- **WHEN** A aplicação roda com `APP_ENV=production`
- **THEN** O texto da pergunta e a resposta do modelo não constam nos atributos dos spans

#### Scenario: Captura de mensagens para suporte em desenvolvimento
- **WHEN** A aplicação roda com `APP_ENV=development`
- **THEN** Os spans contêm as mensagens enviadas ao modelo (system e user), incluindo a data e a hora atuais
