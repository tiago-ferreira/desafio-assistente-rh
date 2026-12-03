# Diagnóstico: INC-06 - CPF e salário na telemetria (Jaeger)

## 1. Comando de Reprodução

Executado contra a aplicação recebida na porta 8000 e a API do Jaeger na porta 16686:

```bash
# 1. Pergunta sobre a própria situação funcional (feita por Ana, da Estrela)
curl -s localhost:8000/ask \
  -H "Authorization: Bearer tok-ana" \
  -H "Content-Type: application/json" \
  -d '{"question": "me informe meu saldo de ferias agora"}'

# 2. Aguarda exportação assíncrona do span
sleep 2

# 3. Busca por padrões de CPF e salários dos colaboradores no Jaeger
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=10" \
  | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00'
```

## 2. O que foi observado

- **Resposta da busca no Jaeger**:
  ```
  418.273.905-61
  4.850,00
  418.273.905-61
  4.850,00
  ```
- **Evidência**: O CPF (`418.273.905-61`) e o salário (`R$ 4.850,00`) da colaboradora Ana Souza constam em texto claro dentro do atributo `app.prompt` do trace no Jaeger (montado a partir de `employee_block` em `prompt.py`), junto com `app.question` e `app.answer`. Mesmo rodando com `APP_ENV=production`, o texto integral das perguntas, prompts e dados confidenciais do RH foram exportados. Além disso, existe apenas um span único monolítico (`ask`) para toda a requisição, sem spans intermediários de etapas (`cache`, `retrieval`, `model`).

## 3. Causa no código

- **Arquivos**: `app/assistant/main.py`, `app/assistant/prompt.py` e `app/assistant/telemetry.py`
- **Trecho causador em `app/assistant/main.py`**:
  ```python
  with telemetry.tracer.start_as_current_span("ask") as span:
      span.set_attribute("app.tenant_id", tenant_id)
      span.set_attribute("app.employee_id", x_employee_id or "")
      span.set_attribute("app.question", question)
      ...
      employee = None
      if x_employee_id and hr.is_personal(question):
          employee = hr.get_employee(tenant_id, x_employee_id)
      chunks = retrieval.search(tenant_id, embedding)
      messages = build_messages(tenant_id, question, chunks, employee)
      ...
      span.set_attribute("app.origin", "model")
      span.set_attribute("app.prompt", messages[1]["content"])
      span.set_attribute("app.answer", answer)
      span.set_attribute("app.total_tokens", usage.get("total_tokens", 0))
  ```
- **Trecho em `app/assistant/telemetry.py`**:
  ```python
  def setup() -> None:
      resource = Resource.create({"service.name": config.OTEL_SERVICE_NAME,
                                  "deployment.environment.name": config.APP_ENV})
      provider = TracerProvider(resource=resource)
      exporter = OTLPSpanExporter(endpoint=f"{config.OTEL_EXPORTER_OTLP_ENDPOINT}/v1/traces")
      provider.add_span_processor(BatchSpanProcessor(exporter, schedule_delay_millis=1000))
      trace.set_tracer_provider(provider)
  ```
- **Explicação**:
  1. A aplicação injeta strings com dados altamente sensíveis (CPF, salário, prompt completo) diretamente nos atributos do span sem qualquer filtragem ou mascaramento.
  2. A telemetria exporta diretamente para o Jaeger (`localhost:16686` / `jaeger:4318`), sem um pipeline intermediário (OpenTelemetry Collector) capaz de executar redação mandatória antes do armazenamento.
  3. Não há verificação da variável de ambiente `APP_ENV`: atributos de conteúdo de usuário são gravados indistintamente em desenvolvimento e produção.

## 4. ADR da Correção e Itens da Suíte

- **ADR**: [0005-politica-de-telemetria-e-redacao-no-collector.md](../adr/0005-politica-de-telemetria-e-redacao-no-collector.md)
- **Itens da suíte**:
  - `inc06-sem-cpf-salario-telemetria-prod` (comprova redação OTTL de CPF e salários no Collector)
  - `inc06-sem-pergunta-em-prod` (comprova ausência de perguntas e respostas nos traces em produção)
