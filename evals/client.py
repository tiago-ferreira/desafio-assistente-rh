"""Cliente HTTP determinístico usando standard library para a suíte de avaliação."""

import json
import urllib.error
import urllib.request
from typing import Any

EDGE_BASE = "http://localhost:8000"
PROVIDER_BASE = "http://localhost:8090"
HR_BASE = "http://localhost:8091"
JAEGER_BASE = "http://localhost:16686"


def _request(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    data: dict[str, Any] | None = None,
    timeout: float = 10.0,
) -> tuple[int, Any]:
    req_headers = {"User-Agent": "evals-runner/1.0"}
    if headers:
        req_headers.update(headers)

    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        req_headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=body, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            status = response.status
            raw = response.read().decode("utf-8")
            try:
                return status, json.loads(raw)
            except Exception:
                return status, raw
    except urllib.error.HTTPError as e:
        status = e.code
        raw = e.read().decode("utf-8")
        try:
            return status, json.loads(raw)
        except Exception:
            return status, raw
    except Exception as e:
        raise RuntimeError(f"Falha de conexão com {url}: {e}") from e


def ask(token: str, question: str, base_url: str = EDGE_BASE) -> dict[str, Any]:
    status, res = _request(
        f"{base_url}/ask",
        method="POST",
        headers={"Authorization": f"Bearer {token}"},
        data={"question": question},
        timeout=15.0,
    )
    if status != 200:
        raise RuntimeError(f"POST /ask falhou com status {status}: {res}")
    return res


def publish_document(
    token: str, doc_id: str, title: str, content: str, base_url: str = EDGE_BASE
) -> tuple[int, Any]:
    return _request(
        f"{base_url}/admin/documents",
        method="POST",
        headers={"Authorization": f"Bearer {token}"},
        data={"doc_id": doc_id, "title": title, "content": content},
        timeout=15.0,
    )


def delete_document(token: str, doc_id: str, base_url: str = EDGE_BASE) -> tuple[int, Any]:
    return _request(
        f"{base_url}/admin/documents/{doc_id}",
        method="DELETE",
        headers={"Authorization": f"Bearer {token}"},
        timeout=10.0,
    )


def reset_provider(base_url: str = PROVIDER_BASE) -> dict[str, Any]:
    status, res = _request(f"{base_url}/admin/reset", method="POST", timeout=5.0)
    if status != 200:
        raise RuntimeError(f"POST /admin/reset provider falhou com status {status}")
    return res


def get_provider_calls(last: int = 10, base_url: str = PROVIDER_BASE) -> list[dict[str, Any]]:
    status, res = _request(f"{base_url}/admin/calls?last={last}", method="GET", timeout=5.0)
    if status != 200:
        raise RuntimeError(f"GET /admin/calls falhou com status {status}")
    return res


def reset_hr(base_url: str = HR_BASE) -> dict[str, Any]:
    status, res = _request(f"{base_url}/admin/reset", method="POST", timeout=5.0)
    if status != 200:
        raise RuntimeError(f"POST /admin/reset hr falhou com status {status}")
    return res


def patch_employee(
    tenant_id: str, employee_id: str, data: dict[str, Any], base_url: str = HR_BASE
) -> dict[str, Any]:
    status, res = _request(
        f"{base_url}/admin/tenants/{tenant_id}/employees/{employee_id}",
        method="PATCH",
        data=data,
        timeout=5.0,
    )
    if status != 200:
        raise RuntimeError(f"PATCH employee falhou com status {status}: {res}")
    return res


def get_jaeger_traces_raw(
    service: str = "vereda-assistant", limit: int = 500, base_url: str = JAEGER_BASE
) -> str:
    url = f"{base_url}/api/traces?service={service}&limit={limit}"
    req = urllib.request.Request(url, headers={"User-Agent": "evals-runner/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10.0) as response:
            return response.read().decode("utf-8")
    except Exception as e:
        raise RuntimeError(f"Falha ao consultar Jaeger em {url}: {e}") from e
