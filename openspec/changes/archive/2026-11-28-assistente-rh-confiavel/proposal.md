# Proposal

## Why

O assistente de IA da Vereda RH apresentou seis incidentes em produção que geraram respostas incorretas com status `200 OK`: contaminação cross-tenant de benefícios, vazamento de dados pessoais entre colaboradores, persistência de dados de documentos revogados, aumento descontrolado de custos com perda de cache do provider, vulnerabilidade a injeções indiretas de prompt com exfiltração de dados e vazamento de PII/salários na telemetria. 

Esta mudança estabelece uma arquitetura confiável ao redor das chamadas de IA, introduzindo isolamento multi-tenant determinístico, governança de ciclo de vida de dados derivados, otimização de prefix caching, defesa em profundidade contra conteúdo hostil fora do modelo, telemetria segura com OTel Collector e um gate de qualidade pareado local e em CI.

## What Changes

- **Isolamento de Cache de Respostas (INC-01 e INC-02)**: Adiciona `tenant_id` à chave dos caches exato e semântico. Implementa bypass total de cache para perguntas que envolvam dados pessoais e dinâmicos de colaboradores consultados no `hr-fake`.
- **Invalidação e Ciclo de Vida do Índice (INC-03)**: Torna a deleção e atualização de documentos transacionalmente consistente, expurgando chunks vetoriais órfãos no pgvector e invalidando as entradas de cache do tenant afetado.
- **Otimização de Prompt Caching do Provider (INC-04)**: Reorganiza a estrutura do system prompt para preservar um prefixo estático determinístico superior a 1.024 tokens, posicionando dados voláteis (data/hora atual) em local que não invalide o match de prefixo.
- **Defesa Arquitetural contra Conteúdo Hostil (INC-05)**: Implementa validação síncrona no upload de documentos (`POST /admin/documents`), rejeitando com `422 Unprocessable Entity` conteúdos que contenham instruções dirigidas ao assistente ou padrões de exfiltração de credenciais/PII, mantendo documentos legítimos aceitos.
- **Governança de Telemetria e Redação de PII (INC-06)**: Adiciona o serviço `otel-collector` intermediando o envio de traces ao Jaeger. Implementa redação de CPF e valores de salário via regras OTTL no Collector, além de spans por etapa (`cache`, `retrieval`, `model`) com atributos GenAI Semantic Conventions e política de captura de conteúdo controlada por ambiente (`production` vs `development`).
- **Suíte de Avaliação e Quality Gate (Requisito 2 e 7)**: Desenvolve suíte determinística em `evals/` cobrindo o golden dataset, itens de regressão dos 6 incidentes e 4 formas de ataque hostil. Gera a baseline `v1-baseline.json` na tag `v1-baseline` e implementa o script do gate com comparação pareada item a item e workflow no GitHub Actions.

## Capabilities

### New Capabilities

- `response-caching`: Gerenciamento e isolamento de cache exato e semântico particionados por tenant e regras de bypass para dados individuais de colaboradores.
- `knowledge-indexing`: Sincronização e expurgo consistente do índice vetorial (pgvector) e invalidação de derivados na criação, atualização e remoção de documentos oficiais.
- `provider-prompt-caching`: Formatação determinística de mensagens e prompts visando maximização de reaproveitamento de prefixo (>= 1.024 tokens) na API do provider simulado.
- `hostile-content-defense`: Validação e proteção arquitetural contra injeção indireta de prompt e exfiltração de dados em documentos enviados pelo RH.
- `telemetry-governance`: Instrumentação distribuída com spans granulares por etapa de RAG, convenções semânticas GenAI e pipeline de redação de PII via OpenTelemetry Collector.
- `evaluation-gate`: Suíte de avaliação determinística, captura de baseline e mecanismo de comparação pareada executável localmente e em esteira de CI.

### Modified Capabilities

<!-- Nenhuma capability existente sob openspec/specs/. -->

## Impact

- **Código da Aplicação (`app/assistant/`)**: Alterações em `main.py`, `cache.py`, `knowledge.py`, `retrieval.py`, `hr.py`, `prompt.py`, `telemetry.py` e rotas administrativas.
- **Infraestrutura Compose (`compose.yaml`)**: Adição do serviço `otel-collector` e integração de rede com `app` e `jaeger`.
- **Novo Módulo de Telemetria (`otel/`)**: Criação da configuração do Collector (`otel-collector-config.yaml`).
- **Novo Módulo de Avaliação (`evals/`)**: Implementação do runner da suíte, gerador de baseline e script do gate.
- **Documentação e ADRs (`docs/`)**: Criação de `docs/incidents/INC-01.md` a `INC-06.md`, `docs/threat-model.md` e ADRs em `docs/adr/`.
- **CI/CD (`.github/workflows/`)**: Criação do workflow de validação do gate em PR e push na `main`.
