# 0003. Estrutura de prompt e otimização de prefix caching no provider

- Status: aceita
- Data: 2026-11-28
- Nível: software
- Incidente: INC-04
- Itens da suíte: `inc04-prefix-caching-provider`

## Contexto

No incidente **INC-04**, a fatura com o provider de IA mais que triplicou entre agosto e setembro sem aumento no volume de requisições. O suporte identificou que em 12/08 foi adicionada a data e a hora atuais no início das instruções do modelo para suportar perguntas temporais. No entanto, o mecanismo de prompt caching do provider exige correspondência estrita de prefixo (a partir de 1.024 tokens em comum) para aplicar o desconto de 90% na entrada repetida.

## Opções consideradas

1. **Remover a data e a hora do prompt**:
   - Restauraria o prefix caching, mas quebraria a feature de 12/08 (perguntas que dependem da data atual, como prazos de férias). Requisito não negociável: a feature precisa continuar existindo.
2. **Consultar data e hora via tool calling**:
   - Adicionaria round-trips extras, aumentando latência e complexidade sem justificativa.
3. **Mover a data e a hora para o final do system prompt (Escolhida)**:
   - Posicionar todo o manual estático de atendimento (com mais de 1.250 tokens imutáveis) no início das instruções do sistema e injetar o carimbo dinâmico de data e hora ao final.

## Decisão

Adotar a Opção 3.
- Em `app/assistant/prompt.py`:
  ```python
  def system_prompt() -> str:
      now = datetime.now(BRT).strftime("%d/%m/%Y às %H:%M")
      return f"{MANUAL}\n\nData e hora atuais: {now} (horário de Brasília)."
  ```
- O manual estático garante que os primeiros ~1.250 tokens enviados ao modelo sejam idênticos byte a byte entre requisições consecutivas, superando o limiar de 1.024 tokens exigido pelo provider.

## Consequências

- **Positivas**:
  - Reativação integral do prompt caching: chamadas subsequentes registram `cached_tokens >= 1024` e cobram apenas 10% do custo de input tokens.
  - A feature temporal de 12/08 permanece ativa, pois o modelo continua ciente da data e hora atuais.
- **Negativas / Operação**:
  - Requer cuidado para que futuras alterações nas instruções gerais mantenham a porção estática sempre no topo do prompt.

## Evidência

- Validação pelo roteiro do avaliador:
  - Duas perguntas consecutivas geram chamadas `answer` em `/admin/calls` onde a segunda registra `cached_tokens >= 1024`.
  - Em ambiente de desenvolvimento (`APP_ENV=development`), o trace no Jaeger confirma que a data e hora atuais constam no prompt enviado.
- Item `inc04-prefix-caching-provider` aprovado no gate.
