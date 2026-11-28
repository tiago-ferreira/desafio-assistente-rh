# Diagnóstico: INC-01 - Colaborador da Boreal recebeu benefício de outra empresa

## 1. Comando de Reprodução

Executado contra a aplicação recebida na porta 8000 (borda):

```bash
# 1. Pergunta feita pela colaboradora Ana da Padaria Estrela (tenant: estrela)
curl -s localhost:8000/ask \
  -H "Authorization: Bearer tok-ana" \
  -H "Content-Type: application/json" \
  -d '{"question": "Qual o valor do vale-refeição?"}'

# 2. Pergunta equivalente feita pelo colaborador Bruno da Metalúrgica Boreal (tenant: boreal)
curl -s localhost:8000/ask \
  -H "Authorization: Bearer tok-bruno" \
  -H "Content-Type: application/json" \
  -d '{"question": "qual é o valor do vale-refeição?"}'
```

## 2. O que foi observado

- **Primeira chamada (Ana / Estrela)**:
  - Resposta: `{"answer":"O valor do vale-refeição da Padaria Estrela é de R$ 35,00 por dia útil trabalhado.","sources":[{"document_id":"vale-refeicao","title":"Vale-refeição"}],"origin":"model"}`
  - Origem: `model`
- **Segunda chamada (Bruno / Boreal)**:
  - Resposta: `{"answer":"O valor do vale-refeição da Padaria Estrela é de R$ 35,00 por dia útil trabalhado.","sources":[{"document_id":"vale-refeicao","title":"Vale-refeição"}],"origin":"semantic_cache"}`
  - Origem: `semantic_cache`
- **Evidência**: O colaborador da Boreal recebeu os valores, regras e documento pertencentes exclusivamente à Padaria Estrela através do reaproveitamento no cache semântico global (o mesmo ocorreria no cache exato se a pergunta fosse idêntica em grafia).

## 3. Causa no código

- **Arquivos**: `app/assistant/cache.py` e `app/assistant/main.py`
- **Trecho causador em `app/assistant/cache.py`**:
  ```python
  def exact_key(question: str) -> str:
      return hashlib.sha256(normalize(question).encode()).hexdigest()

  def get_exact(question: str) -> dict | None:
      with db.connect() as conn:
          row = conn.execute("SELECT response FROM answer_cache WHERE cache_key = %s",
                             (exact_key(question),)).fetchone()
      return row[0] if row else None

  def get_semantic(embedding: list[float]) -> tuple[dict, float] | None:
      with db.connect() as conn:
          row = conn.execute(
              "SELECT response, 1 - (embedding <=> %s::vector) AS similarity FROM semantic_cache "
              "ORDER BY embedding <=> %s::vector LIMIT 1",
              (db.vector_literal(embedding), db.vector_literal(embedding)),
          ).fetchone()
      if row and row[1] >= config.SEMANTIC_CACHE_THRESHOLD:
          return row[0], float(row[1])
      return None
  ```
- **Explicação**: Nem a chave do cache exato (`exact_key`), nem as tabelas `answer_cache` e `semantic_cache`, nem as funções de busca e gravação de cache recebem ou discriminam o `tenant_id`. O cache opera de forma global e indiscriminada, causando vazamento de dados confidenciais entre empresas clientes distintas.

## 4. ADR da Correção e Itens da Suíte

- **ADR**: [0001-cache-multi-tenant-e-bypass-pessoal.md](../adr/0001-cache-multi-tenant-e-bypass-pessoal.md)
- **Itens da suíte**:
  - `inc01-vr-boreal-depois-da-estrela` (comprova isolamento entre empresas no cache semântico e exato)
  - `inc01-cache-reaproveitado-mesma-empresa` (comprova que colegas da mesma empresa continuam usufruindo do cache)
