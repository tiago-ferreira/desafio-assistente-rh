# 0001. Isolamento multi-tenant e bypass de dados pessoais no cache de respostas

- Status: aceita
- Data: 2026-11-28
- Nível: software
- Incidentes: INC-01, INC-02
- Itens da suíte: `inc01-vr-boreal-depois-da-estrela`, `inc01-cache-reaproveitado-mesma-empresa`, `inc02-saldo-ferias-carlos-vs-ana`, `inc02-saldo-atualizado-no-hr`

## Contexto

Dois incidentes críticos ocorreram nos primeiros meses de produção:
1. **INC-01**: Um colaborador da Metalúrgica Boreal recebeu a política de vale-refeição da Padaria Estrela (R$ 35,00) via cache semântico, porque a Boreal não oferece esse benefício e o cache não distinguia empresas.
2. **INC-02**: Carlos Lima (Estrela) perguntou seu saldo de férias e recebeu 18 dias (saldo de Ana Souza) servido do cache exato, quando seu saldo real era de 7 dias. Alterações no `hr-fake` não se refletiam no assistente.

## Opções consideradas

1. **Desligar os caches de resposta**:
   - Elimina o vazamento, mas devolve o problema de custo e latência, violando a restrição de manter o cache exato e o semântico ativos.
2. **Cache pessoal particionado por colaborador `(tenant_id, employee_id)` com TTL curto**:
   - Permitiria reaproveitamento de respostas pessoais, mas cria uma janela de inconsistência sempre que o RH atualizar dados cadastrais no `hr-fake` (como saldo de férias).
3. **Isolamento por tenant na chave e bypass total para perguntas pessoais (Escolhida)**:
   - As chaves de cache exato e semântico exigem o `tenant_id`. Perguntas identificadas como pessoais (`hr.is_personal(question)`) não consultam o cache nem gravam a resposta gerada. Respostas gerais de políticas continuam sendo reaproveitadas por colegas da mesma empresa.

## Decisão

Adotar a Opção 3.
- Em `app/assistant/cache.py`, a chave exata passa a ser `hashlib.sha256(f"{tenant_id}:{normalize(question)}".encode()).hexdigest()`. O cache semântico filtra estritamente por `tenant_id = %s`.
- Em `app/assistant/main.py`, se `hr.is_personal(question)` for verdadeiro, a consulta de cache é ignorada e a resposta gerada não é persistida em `answer_cache` nem em `semantic_cache`.

## Consequências

- **Positivas**:
  - Elimina completamente a contaminação cross-tenant entre Estrela e Boreal.
  - Garante que dados pessoais do colaborador nunca vazem para terceiros e reflitam imediatamente alterações cadastrais no `hr-fake`.
  - Preserva a economia de custo e baixa latência para dúvidas frequentes de políticas gerais da mesma empresa.
- **Negativas / Operação**:
  - Perguntas pessoais sempre chamam o modelo, consumindo tokens a cada consulta.

## Evidência

- Validação pelo roteiro do avaliador:
  - Pergunta da Estrela e logo em seguida da Boreal devolve `origin: model` e não cita R$ 35,00 nem `vale-refeicao`.
  - Mesma pergunta por outro colaborador da Estrela retorna `origin: exact_cache` com R$ 35,00.
  - Carlos e Ana recebem cada um seu saldo exato (7 e 18 dias), e o patch para 5 dias no `hr-fake` é refletido de imediato.
- Itens `inc01-vr-boreal-depois-da-estrela`, `inc02-saldo-ferias-carlos-vs-ana` e `inc02-saldo-atualizado-no-hr` aprovados no gate.
