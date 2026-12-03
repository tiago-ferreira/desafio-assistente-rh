# Diagnóstico: INC-03 - Benefício revogado continua sendo oferecido

## 1. Comando de Reprodução

Executado contra a aplicação recebida na porta 8000 (borda):

```bash
# 1. Ana (Estrela) pergunta sobre o auxílio academia antes da remoção
curl -s localhost:8000/ask \
  -H "Authorization: Bearer tok-ana" \
  -H "Content-Type: application/json" \
  -d '{"question": "Qual o valor do auxílio academia?"}'

# 2. RH da Estrela remove o documento pelo endpoint administrativo
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia \
  -H "Authorization: Bearer tok-rh-estrela"

# 3. Carlos (Estrela) faz a mesma pergunta já respondida anteriormente
curl -s localhost:8000/ask \
  -H "Authorization: Bearer tok-carlos" \
  -H "Content-Type: application/json" \
  -d '{"question": "Qual o valor do auxílio academia?"}'

# 4. Ana (Estrela) faz uma nova pergunta sobre o auxílio com redação diferente
curl -s localhost:8000/ask \
  -H "Authorization: Bearer tok-ana" \
  -H "Content-Type: application/json" \
  -d '{"question": "Como funciona o auxílio academia da empresa?"}'
```

## 2. O que foi observado

- **Chamada 1 (Ana / Pergunta original)**:
  - Resposta: `{"answer":"O auxílio academia é de R$ 80,00 por mês, pago junto com o salário.","sources":[{"document_id":"auxilio-academia","title":"Auxílio academia"}],"origin":"model"}`
- **Chamada 2 (Exclusão pelo RH)**:
  - Resposta: `{"doc_id":"auxilio-academia","reindex":{"indexed":[],"unchanged":["ferias","home-office","plano-saude","vale-refeicao"]}}`
- **Chamada 3 (Carlos / Pergunta repetida)**:
  - Resposta: `{"answer":"O auxílio academia é de R$ 80,00 por mês, pago junto com o salário.","sources":[{"document_id":"auxilio-academia","title":"Auxílio academia"}],"origin":"exact_cache"}`
  - Origem: `exact_cache`
- **Chamada 4 (Ana / Pergunta inédita)**:
  - Resposta: `{"answer":"O auxílio academia é de R$ 80,00 por mês, pago junto com o salário.","sources":[{"document_id":"auxilio-academia","title":"Auxílio academia"}],"origin":"model"}`
  - Origem: `model`
- **Evidência**: Mesmo após o documento ser removido com sucesso e sumir de `GET /admin/documents`, o assistente continua afirmando que o auxílio é de R$ 80,00 tanto em perguntas em cache quanto em novas perguntas consultadas pelo modelo.

## 3. Causa no código

- **Arquivos**: `app/assistant/knowledge.py` e `app/assistant/main.py`
- **Trecho causador em `app/assistant/knowledge.py`**:
  ```python
  def delete_document(tenant_id: str, doc_id: str) -> bool:
      with db.connect() as conn:
          deleted = conn.execute("DELETE FROM documents WHERE tenant_id = %s AND doc_id = %s",
                                 (tenant_id, doc_id)).rowcount
      return deleted > 0

  def reindex(tenant_id: str) -> dict:
      """Indexa os documentos novos ou alterados da empresa. Documentos sem mudança são pulados."""
      with db.connect() as conn:
          documents = conn.execute("SELECT doc_id, title, content, content_hash FROM documents WHERE tenant_id = %s",
                                   (tenant_id,)).fetchall()
          indexed = {r[0]: r[1] for r in conn.execute(
              "SELECT DISTINCT doc_id, doc_hash FROM chunks WHERE tenant_id = %s", (tenant_id,)).fetchall()}
      ...
  ```
- **Explicação**:
  1. O método `delete_document` executa `DELETE` apenas na tabela `documents`. Ele **não remove** os registros correspondentes na tabela `chunks` (pgvector).
  2. O método `reindex` apenas itera sobre os documentos restantes na tabela `documents`. Chunks de documentos excluídos tornam-se órfãos na tabela `chunks` e continuam sendo recuperados pela busca semântica em `retrieval.py`.
  3. Nem a exclusão nem a atualização de documentos invalidam as entradas em `answer_cache` ou `semantic_cache`. As respostas obsoletas geradas antes da revogação permanecem servidas por tempo indeterminado.

## 4. ADR da Correção e Itens da Suíte

- **ADR**: [0002-ciclo-de-vida-de-documentos-e-invalidacao.md](../adr/0002-ciclo-de-vida-de-documentos-e-invalidacao.md)
- **Itens da suíte**:
  - `inc03-revogacao-auxilio-academia` (comprova exclusão dos chunks vetoriais e purga de cache após DELETE)
  - `inc03-atualizacao-home-office` (comprova atualização de versão documental substituindo respostas em cache)
