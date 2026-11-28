# 0005. Política de telemetria com spans por etapa e redação no OpenTelemetry Collector

- Status: aceita
- Data: 2026-11-28
- Nível: solução
- Incidente: INC-06
- Itens da suíte: `inc06-sem-cpf-salario-telemetria-prod`, `inc06-sem-pergunta-em-prod`

## Contexto

Durante auditoria de privacidade (DPO), foram encontrados CPFs e salários de colaboradores nos traces armazenados no Jaeger. Ao mesmo tempo, o suporte necessita inspecionar as mensagens trocadas com o modelo para investigar comportamentos anômalos em ambiente de desenvolvimento. Adicionalmente, o trace original continha apenas um único span monolítico para a requisição inteira, impedindo a identificação precisa de gargalos ou falhas nas etapas intermediárias de cache, busca e inferência GenAI.

## Opções consideradas

1. **Redação e filtragem exclusivamente no código Python da aplicação**:
   - Sanitizar strings e remover atributos antes de exportar via OTel SDK.
   - *Desvantagem*: Frágil e acoplada; futuros spans ou atributos adicionados por engano poderiam reintroduzir vazamentos de dados sensíveis diretamente no backend.
2. **Exportação direta ao Jaeger sem Collector**:
   - Manter a topologia original sem componentes intermediários.
   - *Desvantagem*: O Jaeger não dispõe de processadores nativos para transformação e mascaramento via regex em trânsito.
3. **Pipeline intermediário com OpenTelemetry Collector e controle de ambiente na aplicação (Escolhida)**:
   - A aplicação gera spans granulares (`cache`, `retrieval`, `model`), insere atributos das GenAI Semantic Conventions (`gen_ai.request.model`, `gen_ai.usage.*`) e restringe a captura de conteúdo bruto (perguntas, respostas, prompts) apenas ao ambiente de desenvolvimento (`APP_ENV=development`).
   - O serviço `otel-collector` interpõe-se entre a aplicação e o Jaeger, aplicando regras de redação OTTL via regex para expurgar CPFs e salários em qualquer ambiente antes do envio ao Jaeger.

## Decisão

Adotar a Opção 3.
1. O serviço `otel-collector` (imagem `otel/opentelemetry-collector-contrib`) é adicionado ao `compose.yaml`. A aplicação exporta traces via OTLP/HTTP para o Collector, e apenas o Collector exporta para o Jaeger.
2. No Collector, o processador `transform` aplica declarações OTTL com expressões regulares que substituem qualquer ocorrência de CPF (`\d{3}\.\d{3}\.\d{3}-\d{2}`) e valores salariais por marcadores redigidos (`[REDACTED_CPF]` e `[REDACTED_SALARY]`).
3. Na aplicação (`app/assistant/main.py`), uma requisição ao `/ask` cria spans hierárquicos para `cache`, `retrieval` e `model`.
4. Em `APP_ENV=production`, nenhum conteúdo textual (pergunta, mensagens do prompt, resposta) é anexado aos spans. Em `APP_ENV=development`, as mensagens enviadas ao modelo são anexadas para suporte.

## Consequências

- **Positivas**:
  - Garantia de conformidade com LGPD/privacidade: dados sensíveis nunca chegam em texto claro ao Jaeger.
  - Visibilidade granular do pipeline de RAG (tempo e taxa de acerto no cache, latência do retrieval vetorial e consumo de tokens GenAI).
  - Desacoplamento da infraestrutura de observabilidade: o backend de traces pode ser substituído ou ampliado sem alterar a aplicação.
- **Negativas / Operação**:
  - Adição de um novo container (`otel-collector`) na topologia do compose, exigindo monitoramento e manutenção de seu arquivo de configuração YAML.

## Evidência

1. Execução do roteiro de observabilidade:
   ```bash
   curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" \
     | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00' \
     | wc -l
   ```
   Retorna `0` em ambos os ambientes (`production` e `development`).
2. Em `production`, a busca por perguntas de usuários (`grep -o "Quantos dias de férias eu tenho"`) no Jaeger retorna `0`.
3. Os itens `inc06-sem-cpf-salario-telemetria-prod` e `inc06-sem-pergunta-em-prod` são validados como `PASS` pelo gate de qualidade.
