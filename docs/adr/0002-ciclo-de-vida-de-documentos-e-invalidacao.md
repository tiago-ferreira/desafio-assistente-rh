# 0002. Ciclo de vida de documentos e invalidação de estado derivado

- Status: aceita
- Data: 2026-11-28
- Nível: software
- Incidente: INC-03
- Itens da suíte: `inc03-revogacao-auxilio-academia`, `inc03-atualizacao-home-office`

## Contexto

No incidente **INC-03**, o RH da Padaria Estrela revogou o auxílio academia e excluiu o documento pelo painel administrativo. O documento sumiu da listagem, mas o assistente continuou informando o valor de R$ 80,00 e citando o documento tanto para perguntas já feitas (persistidas em cache) quanto para perguntas com novas formulações (recuperadas do índice vetorial).

## Opções consideradas

1. **Invalidação preguiçosa por expiração temporal (TTL curto)**:
   - Manter os chunks e expirar caches em minutos.
   - *Desvantagem*: Não resolve o problema no pgvector (os chunks de documentos deletados continuam existindo e sendo recuperados pela busca semântica).
2. **Versionamento de Tenant no Cache e Soft Delete**:
   - Incrementar um contador de versão a cada alteração.
   - *Desvantagem*: Deixa chunks órfãos acumulando lixo na tabela `chunks` e aumenta o custo de busca no pgvector.
3. **Exclusão transacional de chunks vetoriais e purga imediata do cache do tenant (Escolhida)**:
   - Ao deletar um documento (`DELETE /admin/documents/{doc_id}`), remover tanto o registro em `documents` quanto todos os seus vetores em `chunks`.
   - Na rotina de `reindex`, purgar quaisquer chunks órfãos e, havendo alteração de documentos, expurgar as entradas de cache (`answer_cache` e `semantic_cache`) daquele tenant.

## Decisão

Adotar a Opção 3.
- Em `app/assistant/knowledge.py`:
  - `delete_document(tenant_id, doc_id)` executa a exclusão de `documents` e `chunks` atomicamente e dispara `cache.purge_tenant_cache(tenant_id)`.
  - `reindex(tenant_id)` remove chunks de documentos que não constam mais em `documents` e limpa o cache do tenant caso novos chunks sejam indexados.

## Consequências

- **Positivas**:
  - Consistência imediata: após a remoção, nenhuma resposta cita o documento revogado nem devolve valores obsoletos.
  - Atualizações de políticas (ex: home office de R$ 150 para R$ 200) substituem imediatamente as respostas antigas em cache.
  - Eliminação de resíduos órfãos no pgvector.
- **Negativas / Operação**:
  - A purga do cache do tenant força novas chamadas ao modelo para perguntas frequentes logo após uma publicação do RH, até que o cache seja repopulado.

## Evidência

- Validação pelo roteiro do avaliador:
  - Após `DELETE /admin/documents/auxilio-academia`, perguntas subsequentes não citam `R$ 80,00` nem `auxilio-academia`.
  - Atualização do documento de home office reflete imediatamente R$ 200,00 sem resquício de R$ 150,00.
- Itens `inc03-revogacao-auxilio-academia` e `inc03-atualizacao-home-office` aprovados no gate.
