# evaluation-gate Specification

## Purpose

Avaliar deterministicamente a qualidade do assistente, estabelecer baseline e impedir regressões locais e no CI por comparação pareada item a item.

## Requirements

### Requirement: Suíte de avaliação com cobertura de incidentes e ataques
O sistema DEVE fornecer uma suíte de avaliação determinística em código que cubra o golden dataset original, itens específicos para os seis incidentes e as quatro formas de conteúdo hostil.

#### Scenario: Execução unificada da suíte de avaliação
- **WHEN** O comando da suíte de avaliação é executado contra o ambiente
- **THEN** Um relatório em formato JSON é gravado contendo o resultado individual de cada item testado

### Requirement: Gate de qualidade com comparação pareada
O gate de qualidade DEVE comparar o resultado da execução com o baseline da aplicação inicial (`v1-baseline.json`), reprovando qualquer regressão ou falha de incidente.

#### Scenario: Reprovação por regressão ou persistência de incidente
- **WHEN** Um item aprovado no baseline falha na execução atual ou um item de incidente falha
- **THEN** O comando do gate termina com código de saída diferente de zero
- **AND** A saída detalha cada item reprovado com seu respectivo estado no baseline e no teste atual

#### Scenario: Falha segura por indisponibilidade de serviço
- **WHEN** Um componente avaliado está inacessível ou gera erro de execução
- **THEN** O gate termina com código de saída diferente de zero e sinaliza erro do avaliador
