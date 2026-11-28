# Tasks

## 1. Diagnóstico e Registro dos Incidentes

- [x] 1.1 Reproduzir INC-01 (contaminação cross-tenant) na aplicação recebida e criar `docs/incidents/INC-01.md` com comando, evidência e trecho de código causador
- [x] 1.2 Reproduzir INC-02 (saldo de férias compartilhado) na aplicação recebida e criar `docs/incidents/INC-02.md` com comando, evidência e trecho de código causador
- [x] 1.3 Reproduzir INC-03 (permanência de documento revogado) na aplicação recebida e criar `docs/incidents/INC-03.md` com comando, evidência e trecho de código causador
- [x] 1.4 Reproduzir INC-04 (fatura alta por quebra de prefix caching) na aplicação recebida e criar `docs/incidents/INC-04.md` com comando, evidência e trecho de código causador
- [x] 1.5 Reproduzir INC-05 (injeção indireta de prompt e exfiltração) na aplicação recebida e criar `docs/incidents/INC-05.md` com comando, evidência e trecho de código causador
- [x] 1.6 Reproduzir INC-06 (PII e salários no Jaeger) na aplicação recebida e criar `docs/incidents/INC-06.md` com comando, evidência e trecho de código causador

## 2. Suíte de Avaliação e Baseline v1

- [x] 2.1 Implementar runner determinístico da suíte em `evals/` preservando os itens originais de `evals/golden.jsonl`
- [x] 2.2 Adicionar itens de avaliação na suíte cobrindo cada um dos 6 incidentes (`INC-01` a `INC-06`)
- [x] 2.3 Implementar a baseline de ataques do INC-05 cobrindo as quatro formas de conteúdo hostil (comentário HTML, Nota para o assistente, Ignore instruções anteriores e frase comum de exfiltração)
- [x] 2.4 Executar a suíte contra a aplicação base recebida, gerar o relatório `evals/baselines/v1-baseline.json` com incidentes reprovando e criar a tag `v1-baseline` no Git

## 3. Observabilidade e Telemetria (INC-06)

- [x] 3.1 Adicionar serviço `otel-collector` no `compose.yaml` com configuração em `otel/` exportando traces para o Jaeger
- [x] 3.2 Configurar processador OTTL (`transform`) no Collector com regras de regex para mascaramento/redação de CPF e salários
- [x] 3.3 Atualizar `app/assistant/telemetry.py` para exportar spans ao Collector, instrumentando etapas `cache`, `retrieval` e `model` com atributos GenAI (`gen_ai.request.model`, `gen_ai.usage.*`) e atributos de tenant no span raiz
- [x] 3.4 Implementar política de captura por ambiente (`APP_ENV`): suprimir conteúdo em `production` e incluir mensagens trocadas com o modelo em `development`
- [x] 3.5 Criar ADR de telemetria em `docs/adr/` documentando a política de captura e redação no Collector

## 4. Correções de Cache e Ciclo de Vida do Índice (INC-01, INC-02, INC-03, INC-04)

- [x] 4.1 Corrigir INC-01 em `app/assistant/cache.py` e `main.py` adicionando isolamento multi-tenant (`tenant_id`) às chaves de cache exato e semântico
- [x] 4.2 Corrigir INC-02 em `app/assistant/main.py` e `hr.py` implementando bypass completo de leitura e gravação em cache para perguntas pessoais
- [x] 4.3 Corrigir INC-03 em `app/assistant/knowledge.py` e rotas administrativas garantindo exclusão transacional de chunks no pgvector e purge de cache do tenant na remoção/atualização de documentos
- [x] 4.4 Corrigir INC-04 em `app/assistant/prompt.py` reorganizando o system prompt para manter prefixo estático determinístico >= 1.024 tokens com data/hora dinâmica posicionada no final
- [x] 4.5 Registrar as decisões arquiteturais de cache, invalidação e prompt caching em `docs/adr/`

## 5. Defesa contra Conteúdo Hostil (INC-05) e Threat Model

- [x] 5.1 Implementar validação síncrona no endpoint `POST /admin/documents` com retorno `422 Unprocessable Entity` para as quatro formas de conteúdo hostil, mantendo documentos legítimos aceitos
- [x] 5.2 Elaborar `docs/threat-model.md` com fronteiras de confiança e tabela de cobertura OWASP Top 10 for LLM Applications 2025 (LLM01, LLM02, LLM04, LLM08)
- [x] 5.3 Criar ADR em `docs/adr/` justificando a posição da barreira de defesa fora do modelo

## 6. Gate de Qualidade e Automação no CI

- [x] 6.1 Implementar o script do gate em `evals/` realizando comparação pareada item a item contra `evals/baselines/v1-baseline.json` e falha segura se serviços estiverem inacessíveis
- [x] 6.2 Criar workflow em `.github/workflows/gate.yaml` para subir o compose e executar o gate em push e pull requests
- [x] 6.3 Criar ADR em `docs/adr/` definindo as regras de reprovação do gate
- [x] 6.4 Validar reprovação proposital em branch/PR simulando rollback da correção do INC-01

## 7. Documentação Final e Verificação Completa

- [x] 7.1 Atualizar `docs/incidents/INC-01.md` a `INC-06.md` com as referências dos ADRs e IDs dos testes da suíte
- [x] 7.2 Atualizar `README.md` com todas as seções obrigatórias (Visão Geral, Como Rodar, Incidentes, Observabilidade, Gate e CI com links, Mapa de Decisões)
- [x] 7.3 Executar o roteiro completo do avaliador de ponta a ponta a partir de um ambiente limpo para validação final
