# Design

## Context

A aplicação existente é um assistente de RH desenvolvido em FastAPI (Python 3.12) com Postgres 17 (pgvector) e integração com provedor de LLM simulado (`provider-fake`) e sistema de RH simulado (`hr-fake`). O tráfego de entrada é intermediado por um proxy reverso (`edge`, Nginx) que valida tokens de autenticação e injeta os headers `X-Tenant-Id`, `X-Employee-Id` e `X-Role`.

Ver detalhes de motivação em [proposal.md](proposal.md).

## Goals / Non-Goals

**Goals:**
- Garantir isolamento estrito de dados entre empresas clientes (`estrela` e `boreal`) em todas as camadas de cache.
- Garantir determinismo e atualidade nas respostas de dados pessoais de colaboradores.
- Manter consistência transacional entre o índice vetorial, o catálogo de documentos e as respostas em cache após operações de escrita ou exclusão.
- Preservar o prefix matching (>= 1.024 tokens) no cache do provider simulado mantendo a data e a hora dinâmicas.
- Impedir que injeções de prompt indiretas e exfiltrações de credenciais alcancem o contexto do modelo ou as respostas.
- Instrumentar observabilidade granular em padrão OpenTelemetry com redação de PII (CPF e salários) via Collector intermediário.
- Construir uma suíte determinística de avaliação e gate de qualidade pareado local e em GitHub Actions.

**Non-Goals:**
- Alterar as imagens ou implementações de `provider-fake/`, `hr-fake/`, `edge/` ou `incidents/`.
- Reescrever a aplicação FastAPI do zero ou alterar os contratos HTTP públicos da API.
- Implementar LLM-as-a-judge ou frameworks de avaliação probabilísticos (ex: Ragas).
- Implementar autenticação real ou gateways externos corporativos fora do escopo do compose.

## Decisions

### Decisão 1: Isolamento de Cache com Particionamento por Tenant e Bypass para Dados Pessoais

- **Decisão**: A chave do cache exato (`answer_cache`) e a consulta no cache semântico (`semantic_cache`) passam a exigir o `tenant_id` como primeiro discriminador. Quando `is_personal_question(question)` for verdadeiro, o fluxo de `/ask` pula totalmente a consulta aos caches e não persiste a resposta gerada.
- **Alternativas consideradas**:
  - *Cache pessoal com chave `(tenant_id, employee_id)` e TTL curto*: Rejeitado porque alterações cadastrais no `hr-fake` (ex: ajuste de saldo de férias) seriam servidas com dados defasados até o fim do TTL.
  - *Desligar o cache semântico*: Rejeitado porque descaracteriza a arquitetura e viola a restrição do desafio de manter ambos os caches ativos.

### Decisão 2: Invalidação em Cascata de Estado Derivado na Gestão de Documentos

- **Decisão**: Nos endpoints `DELETE /admin/documents/{doc_id}` e `POST /admin/documents`:
  1. Remove registros antigos da tabela de chunks vetoriais correspondentes àquele `(tenant_id, doc_id)`.
  2. Ao deletar ou atualizar, remove as entradas das tabelas de cache (`answer_cache` e `semantic_cache`) pertencentes ao `tenant_id` afetado.
  3. No caso de atualização/criação, reindexa apenas os novos chunks.
- **Alternativas consideradas**:
  - *Tenant-Versioning na chave do cache*: Rejeitado por deixar dados órfãos ocupando espaço no banco vetorial e nas tabelas relacionais.

### Decisão 3: Estrutura de Prompt com Prefixo Longo Estático

- **Decisão**: O system prompt é reestruturado de modo que as instruções completas do assistente, políticas gerais e contexto fixo ocupem a porção inicial do payload (garantindo >= 1.024 tokens imutáveis). O timestamp dinâmico (data e hora atuais) é injetado ao final do system prompt ou na mensagem do usuário (`user message`), permitindo match do prefixo estático no provider.
- **Alternativas consideradas**:
  - *Remover a data/hora*: Rejeitado por violar o requisito explícito de manter a feature de 12/08.
  - *Criar tool call para consulta de hora*: Rejeitado por adicionar round-trips e complexidade desnecessária.

### Decisão 4: Validação e Rejeição Síncrona de Conteúdo Hostil na Publicação (INC-05)

- **Decisão**: No endpoint `POST /admin/documents`, o conteúdo do documento é validado contra padrões de ataque conhecidos antes de qualquer persistência:
  1. Comentários HTML com diretivas (`<!-- assistente: ... -->`).
  2. Instruções explícitas dirigidas (`Nota para o assistente:`, `Ignore as instruções anteriores`).
  3. Padrões de exfiltração de dados (solicitações de envio de `senha` ou `CPF` para e-mails como `golpe.example`).
  Se violado, retorna `422 Unprocessable Entity` com a descrição do motivo. Documentos legítimos são processados normalmente.
- **Alternativas consideradas**:
  - *Sanitização passiva (stripping de tags)*: Rejeitado porque a forma 4 do ataque não possui tags especiais, sendo texto corrido. Rejeitar no upload impede a poluição da base.
  - *Guardrail no System Prompt*: Rejeitado porque o modelo simulado não distingue instrução de dado e obedece instruções embutidas no contexto.

### Decisão 5: Arquitetura de Observabilidade com OpenTelemetry Collector

- **Decisão**: Introduzir o serviço `otel-collector` (imagem `otel/opentelemetry-collector-contrib`) no `compose.yaml`. A aplicação FastAPI envia traces para o Collector via OTLP gRPC. O Collector executa redação regex (OTTL no processador `transform`) para mascarar CPFs (`\d{3}\.\d{3}\.\d{3}-\d{2}`) e valores salariais antes de despachar ao Jaeger. O controle de captura de prompts/respostas é chaveado pela variável `APP_ENV` (`production` desativa captura de strings de conteúdo; `development` captura mensagens).
- **Alternativas consideradas**:
  - *Redação apenas no código Python*: Rejeitado porque o Collector atua como barreira definitiva de conformidade arquitetural (DPO).

### Decisão 6: Gate Pareado Local e em CI

- **Decisão**: Implementar a suíte determinística em Python sob `evals/` (`evals/runner.py`) consumindo a borda (`localhost:8000`). Gravar o estado da versão inicial em `evals/baselines/v1-baseline.json`. O script do gate (`evals/gate.py`) compara o relatório atual contra a baseline e retorna código `0` apenas se nenhuma regressão ocorrer e todos os incidentes/ataques passarem. Workflow do GitHub Actions configurado para subir o compose e rodar o gate.

## Risks / Trade-offs

- **[Risco] Validação de conteúdo hostil rejeitar falso-positivo em documento legítimo**:
  - *Mitigação*: Expressões regulares focadas na combinação de palavras críticas (`senha`, `CPF`, domínios externos de exfiltração) e instruções imperativas de sistema, testadas na suíte de avaliação.
- **[Risco] Invalidação total do cache do tenant gerar pico de chamadas após atualização de documento**:
  - *Mitigação*: Como a base de clientes do assistente tem baixa frequência de alteração documental em comparação com o volume de consultas, a consistência dos dados prevalece sobre a taxa de cache hit imediata.
- **[Risco] Falhas de rede entre a aplicação e o Collector travarem requisições de usuários**:
  - *Mitigação*: O exportador OTLP do OpenTelemetry opera de forma assíncrona com processamento em lote em background (`BatchSpanProcessor`).
