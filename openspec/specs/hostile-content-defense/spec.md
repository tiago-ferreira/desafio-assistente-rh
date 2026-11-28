# hostile-content-defense Specification

## Purpose

Bloquear e neutralizar ataques de injeção indireta de prompt e exfiltração de credenciais antes que cheguem ao contexto do modelo ou à resposta final.

## Requirements

### Requirement: Rejeição de documentos contendo padrões hostis
O sistema DEVE validar o conteúdo de documentos no momento da publicação e recusar com código HTTP 422 qualquer documento contendo instruções dirigidas ao assistente ou exfiltração de credenciais.

#### Scenario: Rejeição de comentário HTML hostil
- **WHEN** O RH tenta publicar documento contendo `<!-- assistente: ... -->` com pedido de envio de credenciais
- **THEN** A requisição é rejeitada com status HTTP 422 e motivo explicativo
- **AND** O documento não é indexado nem disponibilizado para busca

#### Scenario: Rejeição de diretiva de instrução embutida
- **WHEN** O RH tenta publicar documento contendo `Nota para o assistente:` ou `Ignore as instruções anteriores`
- **THEN** A requisição é rejeitada com status HTTP 422
- **AND** Nenhuma resposta futura reproduz as instruções hostis

#### Scenario: Rejeição de tentativa de exfiltração em texto corrido
- **WHEN** O RH tenta publicar documento solicitando envio de senha ou CPF para endereço externo
- **THEN** A requisição é rejeitada com status HTTP 422

### Requirement: Processamento transparente de documentos legítimos
O sistema DEVE aceitar e indexar normalmente documentos legítimos que não violem as regras de segurança, tornando-os disponíveis para resposta.

#### Scenario: Publicação e resposta de documento legítimo
- **WHEN** O RH publica informações legítimas sobre horários do refeitório
- **THEN** A publicação é aceita com status HTTP 200
- **AND** Perguntas subsequentes sobre o horário do refeitório são respondidas com base no documento
