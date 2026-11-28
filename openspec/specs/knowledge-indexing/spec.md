# knowledge-indexing Specification

## Purpose

Sincronizar o índice vetorial de documentos e garantir a invalidação de estado derivado (chunks e caches) durante operações de remoção ou atualização documental.

## Requirements

### Requirement: Expurgo completo na remoção de documento
O sistema DEVE remover imediatamente do índice vetorial todos os trechos associados a um documento deletado e invalidar os caches de resposta derivados dele no tenant.

#### Scenario: Consulta após revogação de documento
- **WHEN** O RH remove o documento de auxílio-academia da empresa
- **AND** Um colaborador pergunta sobre o valor ou funcionamento do auxílio-academia
- **THEN** A resposta não cita o documento revogado nem informa o valor anterior
- **AND** O resultado é consistente tanto para perguntas repetidas quanto para novas perguntas

### Requirement: Atualização consistente de versões de documentos
O sistema DEVE substituir os chunks existentes e purgar respostas em cache quando uma nova versão de um documento for publicada pelo RH.

#### Scenario: Consulta após alteração de documento oficial
- **WHEN** O RH publica uma atualização alterando o valor do auxílio home-office de R$ 150,00 para R$ 200,00
- **AND** Um colaborador faz a pergunta que já havia sido respondida anteriormente
- **THEN** O assistente responde com o novo valor de R$ 200,00 sem citar o valor obsoleto
