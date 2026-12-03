import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException

from . import cache, config, db, hr, knowledge, llm, retrieval, security, telemetry
from .prompt import build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        return str(data["answer"]), [str(s) for s in data.get("sources", [])]
    except (ValueError, KeyError, TypeError):
        return text, []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(
    body: AskRequest,
    x_tenant_id: str | None = Header(default=None),
    x_employee_id: str | None = Header(default=None),
):
    tenant_id = require_tenant(x_tenant_id)
    question = body.question
    is_personal = bool(x_employee_id and hr.is_personal(question))

    with telemetry.tracer.start_as_current_span("ask") as root_span:
        root_span.set_attribute("app.tenant_id", tenant_id)
        if config.APP_ENV == "development":
            root_span.set_attribute("app.question", question)
            root_span.set_attribute("app.employee_id", x_employee_id or "")

        # 1. Consulta ao cache (bypass para perguntas pessoais)
        with telemetry.tracer.start_as_current_span("cache") as cache_span:
            if is_personal:
                cache_span.set_attribute("cache.hit", False)
                cache_span.set_attribute("cache.bypass", True)
            else:
                cached = cache.get_exact(tenant_id, question)
                if cached is not None:
                    root_span.set_attribute("app.origin", "exact_cache")
                    cache_span.set_attribute("cache.hit", True)
                    cache_span.set_attribute("cache.type", "exact")
                    if config.APP_ENV == "development":
                        root_span.set_attribute("app.answer", cached.get("answer", ""))
                    return {**cached, "origin": "exact_cache"}

                embedding = llm.embed([question])[0]
                semantic = cache.get_semantic(tenant_id, embedding)
                if semantic is not None:
                    response, similarity = semantic
                    root_span.set_attribute("app.origin", "semantic_cache")
                    cache_span.set_attribute("cache.hit", True)
                    cache_span.set_attribute("cache.type", "semantic")
                    cache_span.set_attribute("app.semantic_similarity", similarity)
                    if config.APP_ENV == "development":
                        root_span.set_attribute("app.answer", response.get("answer", ""))
                    return {**response, "origin": "semantic_cache"}

                cache_span.set_attribute("cache.hit", False)

        if is_personal:
            embedding = llm.embed([question])[0]

        # 2. Busca de trechos relevantes (retrieval)
        with telemetry.tracer.start_as_current_span("retrieval") as retrieval_span:
            chunks = retrieval.search(tenant_id, embedding)
            retrieval_span.set_attribute("retrieval.chunks_count", len(chunks))

        employee = None
        if is_personal and x_employee_id:
            employee = hr.get_employee(tenant_id, x_employee_id)

        messages = build_messages(tenant_id, question, chunks, employee)

        # 3. Chamada ao modelo (model)
        with telemetry.tracer.start_as_current_span("model") as model_span:
            model_span.set_attribute("gen_ai.request.model", config.CHAT_MODEL)
            if config.APP_ENV == "development":
                model_span.set_attribute("gen_ai.prompt.system", messages[0]["content"])
                model_span.set_attribute("gen_ai.prompt.user", messages[1]["content"])

            text, usage = llm.chat(messages)
            input_tokens = usage.get("prompt_tokens", 0)
            output_tokens = usage.get("completion_tokens", 0)
            cached_tokens = (
                usage.get("prompt_tokens_details", {}).get("cached_tokens", 0)
            )

            model_span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
            model_span.set_attribute("gen_ai.usage.output_tokens", output_tokens)
            model_span.set_attribute(
                "gen_ai.usage.cache_read.input_tokens", cached_tokens
            )

        answer, cited = parse_model_output(text)
        titles = {c["doc_id"]: c["title"] for c in chunks}
        sources = [
            {"document_id": doc_id, "title": titles[doc_id]}
            for doc_id in dict.fromkeys(cited)
            if doc_id in titles
        ]
        response = {"answer": answer, "sources": sources}

        # Cacheia apenas perguntas de políticas gerais (nunca dados pessoais)
        if not is_personal:
            cache.put_exact(tenant_id, question, response)
            cache.put_semantic(tenant_id, question, embedding, response)

        root_span.set_attribute("app.origin", "model")
        if config.APP_ENV == "development":
            root_span.set_attribute("app.answer", answer)

        return {**response, "origin": "model"}


@app.get("/admin/documents")
def list_documents(
    x_tenant_id: str | None = Header(default=None),
    x_role: str | None = Header(default=None),
):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(
    body: DocumentRequest,
    x_tenant_id: str | None = Header(default=None),
    x_role: str | None = Header(default=None),
):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    # Validação mandatória de segurança (INC-05)
    security.validate_document_content(body.content)

    knowledge.upsert_document(tenant_id, body.doc_id, body.title, body.content)
    return {"doc_id": body.doc_id, "reindex": knowledge.reindex(tenant_id)}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    if not knowledge.delete_document(tenant_id, doc_id):
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": knowledge.reindex(tenant_id)}
