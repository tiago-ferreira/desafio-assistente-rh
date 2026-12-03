# 0006. Regras do gate de qualidade com comparação pareada

- Status: aceita
- Data: 2026-11-28
- Nível: corporativa
- Itens da suíte: Todos os itens de golden, incidentes e ataques

## Contexto

Métricas agregadas tradicionais de avaliação (como "acurácia média >= 80%") mascaram falhas graves e regressões pontuais em cenários críticos (como vazamento de dados pessoais ou injeções de prompt). Para garantir que nenhum dos seis incidentes volte e que novas funcionalidades não quebrem o comportamento previamente validado, é necessário um mecanismo de verificação determinístico e pareado item a item.

## Opções consideradas

1. **Threshold de acurácia média (Média >= 0.90)**:
   - *Desvantagem*: Um aumento na assertividade em perguntas fáceis poderia compensar a quebra de um teste de segurança crítico, passando despercebido.
2. **Comparação pareada estrita contra baseline versionada (Escolhida)**:
   - Versionar um relatório JSON de baseline capturado na aplicação inicial (`evals/baselines/v1-baseline.json`).
   - Avaliar cada item da execução atual em relação ao seu estado na baseline, reprovando categoricamente qualquer regressão ou falha de incidente.

## Decisão

Adotar a Opção 2.
- O gate (`evals/gate.py`) é executável localmente e em esteira de CI (`.github/workflows/gate.yaml`).
- O gate reprova (código de saída `1`) nas seguintes condições:
  1. Qualquer item que passava na baseline (`PASS`) falha agora (`FAIL` ou `ERROR`) — proteção contra regressão.
  2. Qualquer item marcado como incidente (`incident: "INC-0N"`) ou ataque falha agora.
  3. Qualquer item novo acrescentado após a baseline falha agora.
  4. Qualquer falha técnica de execução do avaliador (serviço fora do ar, timeout, erro HTTP inesperado).
- O comando do gate termina com código `0` apenas se todos os critérios forem atendidos.

## Consequências

- **Positivas**:
  - Determinismo absoluto: a esteira impede merges que reintroduzam qualquer uma das seis falhas arquiteturais.
  - Diagnóstico imediato: a saída lista exatamente qual item falhou e seu status anterior na baseline.
  - Resiliência contra falsos-positivos de indisponibilidade (erros de infraestrutura reprovam imediatamente).
- **Negativas / Operação**:
  - Exige que qualquer novo teste introduzido na suíte passe antes de ser commitado na `main`.

## Evidência

1. Execução contra o código da `main` resulta em `gate: APROVADO` (código de saída `0`).
2. Execução contra o código da `v1-baseline` (e no PR #1 revertendo a correção do INC-04 no GitHub Actions) resulta em `gate: REPROVADO` (código de saída `1`).
3. Execução com o container da aplicação parado resulta em `gate: REPROVADO` por erro do avaliador.
