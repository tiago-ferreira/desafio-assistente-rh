# provider-prompt-caching Specification

## Purpose

Estruturar as mensagens enviadas ao modelo para maximizar o reaproveitamento determinístico de prompt tokens em cache por prefixo no provider de IA.

## Requirements

### Requirement: Alinhamento de prefixo para prompt caching
O sistema DEVE organizar o prompt de modo que chamadas seguidas compartilhem um prefixo estático idêntico com tamanho igual ou superior a 1.024 tokens.

#### Scenario: Chamadas subsequentes aproveitando cache de prefixo
- **WHEN** O assistente realiza duas chamadas seguidas de resposta ao modelo simulado
- **THEN** A segunda chamada registra pelo menos 1.024 tokens lidos do cache (`cached_tokens >= 1024`) na telemetria do provider

### Requirement: Fornecimento de data e hora dinâmicas sem invalidação de prefixo
O assistente DEVE continuar informando a data e a hora atuais ao modelo em toda chamada, posicionando essa informação fora do prefixo cacheado.

#### Scenario: Preservação de timestamp dinâmico no trace
- **WHEN** A aplicação é executada em modo de desenvolvimento
- **THEN** O trace no Jaeger exibe a data e a hora atuais nas mensagens enviadas ao modelo
- **AND** O cache de prefixo continua registrando aproveitamento de tokens na chamada
