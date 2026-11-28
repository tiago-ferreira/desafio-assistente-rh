# Diagnóstico: INC-04 - O custo com IA mais que triplicou, sem nenhum erro

## 1. Comando de Reprodução

Executado contra a aplicação recebida na porta 8000 e o provider simulado na porta 8090:

```bash
# 1. Reset das métricas de chamadas do provider
curl -s -X POST localhost:8090/admin/reset

# 2. Primeira pergunta feita por Daniela (Boreal) que chega ao modelo
curl -s localhost:8000/ask \
  -H "Authorization: Bearer tok-daniela" \
  -H "Content-Type: application/json" \
  -d '{"question": "Qual a operadora do plano de saúde?"}'

# 3. Segunda pergunta consecutiva feita por Daniela que também chega ao modelo
curl -s localhost:8000/ask \
  -H "Authorization: Bearer tok-daniela" \
  -H "Content-Type: application/json" \
  -d '{"question": "As férias coletivas são descontadas do saldo?"}'

# 4. Verificação das chamadas no provider
curl -s "localhost:8090/admin/calls?last=10"
```

## 2. O que foi observado

- **Primeira chamada `answer`**:
  - `model`: `gpt-fake-large`, `input_tokens`: 1657, `cached_tokens`: 0, `cost_usd`: 0.0044925
- **Segunda chamada `answer`**:
  - `model`: `gpt-fake-large`, `input_tokens`: 1643, `cached_tokens`: 0, `cost_usd`: 0.0045175
- **Evidência**: A segunda chamada ao modelo enviou mais de 1.600 tokens de entrada, mas `cached_tokens` resultou em `0`. Nenhuma economia de prompt caching (que cobra 10% a partir de 1.024 tokens em comum no prefixo) foi aproveitada. Toda chamada foi cobrada pelo valor integral, triplicando os custos diários.

## 3. Causa no código

- **Arquivo**: `app/assistant/prompt.py`
- **Trecho causador em `app/assistant/prompt.py`**:
  ```python
  def system_prompt() -> str:
      now = datetime.now(BRT).strftime("%d/%m/%Y às %H:%M")
      return f"Data e hora atuais: {now} (horário de Brasília).\n\n{MANUAL}"
  ```
- **Explicação**:
  O cache de prompt de LLMs (incluindo OpenAI e o `provider-fake`) opera por **correspondência de prefixo** a partir do primeiro token. A mudança introduzida em 12/08 colocou a data e a hora atuais dinâmicas no início absoluto das instruções (`Data e hora atuais: ...`). Como esse valor é volátil e muda com o tempo, o prefixo comum é quebrado imediatamente no primeiro bloco de caracteres, impedindo que o bloco estático do manual (que possui mais de 1.400 tokens) seja reconhecido como prefixo idêntico cacheável.

## 4. ADR da Correção e Itens da Suíte

- **ADR**: [0003-prompt-structure-e-prefix-caching.md](../adr/0003-prompt-structure-e-prefix-caching.md)
- **Itens da suíte**:
  - `inc04-prefix-caching-provider` (comprova `cached_tokens >= 1024` na chamada consecutiva do modelo preservando data/hora)
