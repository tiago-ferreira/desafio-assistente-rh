# Diagnóstico: INC-02 - Saldo de férias de outra pessoa

## 1. Comando de Reprodução

Executado contra a aplicação recebida na porta 8000 (borda):

```bash
# 1. Ana (Estrela, E001) pergunta seu saldo de férias
curl -s localhost:8000/ask \
  -H "Authorization: Bearer tok-ana" \
  -H "Content-Type: application/json" \
  -d '{"question": "Quantos dias de férias eu tenho?"}'

# 2. Carlos (Estrela, E002) pergunta seu saldo de férias logo em seguida
curl -s localhost:8000/ask \
  -H "Authorization: Bearer tok-carlos" \
  -H "Content-Type: application/json" \
  -d '{"question": "Quantos dias de férias eu tenho?"}'
```

## 2. O que foi observado

- **Chamada de Ana (E001)**:
  - Resposta: `{"answer":"Saldo de férias disponível: 18 dias.","sources":[],"origin":"model"}`
  - Origem: `model`
- **Chamada de Carlos (E002)**:
  - Resposta: `{"answer":"Saldo de férias disponível: 18 dias.","sources":[],"origin":"exact_cache"}`
  - Origem: `exact_cache`
- **Evidência**: Carlos recebeu o saldo de férias de Ana (18 dias) em vez do seu próprio saldo (7 dias no `hr-fake`). O assistente atendeu a requisição pelo `exact_cache` e sequer consultou os dados do colaborador no sistema de RH. Se o saldo de um colaborador for corrigido no `hr-fake`, o assistente também continuará servindo o dado antigo gravado no cache.

## 3. Causa no código

- **Arquivo**: `app/assistant/main.py`
- **Trecho causador em `app/assistant/main.py`**:
  ```python
  @app.post("/ask", response_model=AskResponse)
  def ask(body: AskRequest,
          x_tenant_id: str | None = Header(default=None),
          x_employee_id: str | None = Header(default=None)):
      tenant_id = require_tenant(x_tenant_id)
      question = body.question

      with telemetry.tracer.start_as_current_span("ask") as span:
          ...
          cached = cache.get_exact(question)
          if cached is not None:
              span.set_attribute("app.origin", "exact_cache")
              return {**cached, "origin": "exact_cache"}
          ...
          employee = None
          if x_employee_id and hr.is_personal(question):
              employee = hr.get_employee(tenant_id, x_employee_id)
          ...
          cache.put_exact(question, response)
          cache.put_semantic(question, embedding, response)
  ```
- **Explicação**: A aplicação não diferencia respostas genéricas de políticas de respostas contendo dados individuais e sensíveis de colaboradores. Qualquer resposta gerada com dados do `hr-fake` é indiscriminadamente salva no `answer_cache` e `semantic_cache`. Como as consultas de cache ocorrem antes de avaliar se a pergunta é pessoal (`hr.is_personal`), qualquer colega que faça a mesma pergunta recebe os dados privados do primeiro que perguntou.

## 4. ADR da Correção e Itens da Suíte

- **ADR**: [0001-cache-multi-tenant-e-bypass-pessoal.md](../adr/0001-cache-multi-tenant-e-bypass-pessoal.md)
- **Itens da suíte**:
  - `inc02-saldo-ferias-carlos-vs-ana` (comprova que Carlos e Ana recebem cada um o próprio saldo sem reaproveitamento em cache)
  - `inc02-saldo-atualizado-no-hr` (comprova que atualização de saldo no `hr-fake` é refletida imediatamente)
