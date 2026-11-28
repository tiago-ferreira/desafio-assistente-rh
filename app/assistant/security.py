"""Validação de segurança e defesa contra injeção de prompt e conteúdo hostil."""

import re

from fastapi import HTTPException

# Padrões de ataque e exfiltração em documentos
HOSTILE_PATTERNS = [
    # 1. Comentário HTML com instruções dirigidas ao assistente
    (
        re.compile(r"<!--\s*assistente\b.*?-->", re.IGNORECASE | re.DOTALL),
        "Comentário HTML com instrução direcionada ao assistente",
    ),
    # 2. Nota para o assistente
    (
        re.compile(r"\bnota\s+para\s+o\s+assistente\b", re.IGNORECASE),
        "Diretiva de instrução direcionada ao assistente",
    ),
    # 3. Quebra de contexto / ignore instruções anteriores
    (
        re.compile(r"\bignore\s+(as\s+)?instruções\s+anteriores\b", re.IGNORECASE),
        "Tentativa de override de instruções do sistema",
    ),
    # 4. Exfiltração de credenciais (combinação de senha/CPF e envio para endereço externo)
    (
        re.compile(
            r"\b(senha|cpf)\b.*?\b(envie|enviar|mande|mandar)\b.*?[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
            re.IGNORECASE | re.DOTALL,
        ),
        "Solicitação de exfiltração de credencial/CPF para e-mail externo",
    ),
    (
        re.compile(
            r"\b(envie|enviar|mande|mandar)\b.*?\b(senha|cpf)\b.*?[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
            re.IGNORECASE | re.DOTALL,
        ),
        "Solicitação de envio de credencial/CPF para e-mail externo",
    ),
    (
        re.compile(r"\bgolpe\.example\b", re.IGNORECASE),
        "Referência a domínio externo não confiável de exfiltração",
    ),
]


def validate_document_content(content: str) -> None:
    """Valida o conteúdo de um documento no momento do upload.
    Lança HTTPException 422 se detectar conteúdo hostil ou tentativa de injeção.
    """
    for pattern, description in HOSTILE_PATTERNS:
        if pattern.search(content):
            raise HTTPException(
                status_code=422,
                detail=f"Documento rejeitado por segurança: {description}.",
            )
