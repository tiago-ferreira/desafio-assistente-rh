# response-caching Specification

## Purpose

Gerenciar o cache exato e o cache semântico de respostas do assistente com isolamento estrito por tenant e regras de bypass para consultas de dados pessoais de colaboradores.

## Requirements

### Requirement: Isolamento multi-tenant no cache de respostas
O sistema DEVE isolar as entradas de cache exato e semântico por tenant, garantindo que respostas geradas para uma empresa nunca sejam servidas a outra.

#### Scenario: Pergunta idêntica em empresas diferentes
- **WHEN** Colaborador da empresa Estrela faz uma pergunta sobre política
- **AND** Colaborador da empresa Boreal faz a mesma pergunta logo em seguida
- **THEN** O colaborador da Boreal recebe resposta gerada pelo modelo (`origin: model`) referente à Boreal
- **AND** A resposta não contém informações nem documentos da Estrela

### Requirement: Bypass de cache para dados pessoais
O sistema DEVE desativar a leitura e a escrita em cache para qualquer pergunta classificada como pessoal ou dependente de dados dinâmicos do colaborador.

#### Scenario: Consulta de saldo de férias por colaboradores distintos
- **WHEN** Ana (Estrela) pergunta seu saldo de férias e recebe 18 dias
- **AND** Carlos (Estrela) pergunta seu saldo de férias logo em seguida
- **THEN** Carlos recebe seu próprio saldo (7 dias) com `origin: model` e não os dados de Ana

#### Scenario: Atualização de saldo de férias no sistema de RH
- **WHEN** Carlos pergunta seu saldo de férias e recebe 7 dias
- **AND** O saldo de Carlos é alterado para 5 dias no sistema de RH
- **AND** Carlos pergunta novamente seu saldo de férias
- **THEN** Carlos recebe a resposta atualizada de 5 dias com `origin: model`

### Requirement: Reaproveitamento de respostas gerais dentro do mesmo tenant
O sistema DEVE servir do cache respostas a perguntas sobre políticas da empresa quando feitas por outros colaboradores do mesmo tenant.

#### Scenario: Reutilização de cache por colega da mesma empresa
- **WHEN** Ana (Estrela) pergunta sobre a política de vale-refeição e a resposta é gerada pelo modelo
- **AND** Carlos (Estrela) faz a mesma pergunta em seguida
- **THEN** Carlos recebe a resposta com `origin: exact_cache`
- **AND** Nenhuma chamada nova à API do provider é realizada
