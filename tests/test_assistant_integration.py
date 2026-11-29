"""Assistant integration tests through the REAL Anthropic SDK with a mocked
HTTP transport: wire-format responses, no network, no cost.

They exercise SDK parsing, the provider-neutral loop, tool execution against
the synthetic corpus, and the HTTP endpoint.
"""

import json
from pathlib import Path
from typing import Any

import anthropic
import httpx2
import pytest
from fastapi.testclient import TestClient

from kryvanta.api.app import create_app
from kryvanta.assistant.agent import SYSTEM_PROMPT, ask
from kryvanta.assistant.providers import AnthropicProvider
from kryvanta.assistant.tools import TOOLS
from kryvanta.config import Settings
from kryvanta.services.workspace import Workspace

MODEL = "claude-opus-5-5"
REAL_ANTHROPIC = anthropic.Anthropic  # captured before any monkeypatching


def msg(content: list[dict[str, Any]], stop: str, model: str = MODEL) -> dict[str, Any]:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": content,
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": {"input_tokens": 100, "output_tokens": 20},
    }


def text(t: str) -> dict[str, Any]:
    return {"type": "text", "text": t}


def tool_use(i: str, name: str, inp: dict[str, Any]) -> dict[str, Any]:
    return {"type": "tool_use", "id": i, "name": name, "input": inp}


class ScriptedAPI:
    """Serves scripted wire responses and records every request body."""

    def __init__(self, script: list[tuple[int, dict[str, Any]]]) -> None:
        self.script = list(script)
        self.requests: list[dict[str, Any]] = []

    def handler(self, request: httpx2.Request) -> httpx2.Response:
        assert request.url.host == "api.anthropic.com"
        assert request.url.path == "/v1/messages"
        self.requests.append(json.loads(request.content))
        if not self.script:
            raise AssertionError("Unexpected extra API call")
        status, body = self.script.pop(0)
        return httpx2.Response(status, json=body)

    def client(self) -> anthropic.Anthropic:
        return REAL_ANTHROPIC(
            api_key="sk-test-not-real",
            max_retries=0,
            http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(self.handler)),
        )


@pytest.fixture
def ws(sample_db: Path, tmp_path: Path) -> Workspace:
    return Workspace(sample_db, tmp_path / "results")


def provider(api: ScriptedAPI) -> AnthropicProvider:
    return AnthropicProvider(_client=api.client())


def test_parallel_tool_calls_and_request_shape(ws: Workspace) -> None:
    api = ScriptedAPI(
        [
            (
                200,
                msg(
                    [
                        tool_use("t1", "get_khipu", {"kh": "KH0001"}),
                        tool_use("t2", "compare_khipus", {"a": "KH0001", "b": "KH0002"}),
                    ],
                    "tool_use",
                ),
            ),
            (200, msg([text("**Datos observados**: KH0001 tiene 6 cuerdas.")], "end_turn")),
        ]
    )
    ans = ask(ws, provider(api), "Compara KH0001 y KH0002")
    assert ans.stop == "end" and "6 cuerdas" in ans.answer
    assert [e.tool for e in ans.evidence] == ["get_khipu", "compare_khipus"]
    assert ans.models_used == [MODEL] and ans.usage == {"input_tokens": 200, "output_tokens": 40}
    first, second = api.requests
    assert first["model"] == MODEL and first["system"] == SYSTEM_PROMPT
    assert {t["name"] for t in first["tools"]} == set(TOOLS)
    assert all(t["input_schema"]["additionalProperties"] is False for t in first["tools"])
    assert first["output_config"] == {"effort": "medium"}
    assert "fallbacks" not in first and "thinking" not in first
    # Both results go back in ONE user message, matched by tool_use_id.
    results = second["messages"][-1]["content"]
    assert [r["tool_use_id"] for r in results] == ["t1", "t2"]
    assert all(r["type"] == "tool_result" and r["is_error"] is False for r in results)
    observed = json.loads(results[0]["content"])["observed"]
    assert observed["meta"]["kh"] == "KH0001"


def test_thinking_blocks_round_trip_unchanged(ws: Workspace) -> None:
    thinking = {"type": "thinking", "thinking": "", "signature": "sig-abc"}
    api = ScriptedAPI(
        [
            (200, msg([thinking, tool_use("t1", "corpus_summary", {})], "tool_use")),
            (200, msg([text("Resumen.")], "end_turn")),
        ]
    )
    ask(ws, provider(api), "Resumen del corpus")
    replayed = api.requests[1]["messages"][1]
    assert replayed["role"] == "assistant"
    assert replayed["content"][0] == thinking  # passed back exactly as received


def test_tool_errors_are_reported_to_the_model(ws: Workspace) -> None:
    api = ScriptedAPI(
        [
            (200, msg([tool_use("t1", "get_khipu", {"kh": "KH9999"})], "tool_use")),
            (200, msg([text("No existe KH9999 en los datos.")], "end_turn")),
        ]
    )
    ans = ask(ws, provider(api), "¿Qué es KH9999?")
    result = api.requests[1]["messages"][-1]["content"][0]
    assert result["is_error"] is True and "error" in json.loads(result["content"])
    assert ans.evidence[0].is_error
    # The answer mentions KH9999, which only appears as a failed lookup argument:
    # it is "in the evidence" (the request), so it is not flagged as invented.
    assert ans.unsupported_references == []


@pytest.mark.parametrize(
    ("status", "error_type", "fragment"),
    [
        (401, "authentication_error", "Credenciales"),
        (429, "rate_limit_error", "Límite"),
        (529, "overloaded_error", "Error de la API (529)"),
        (400, "invalid_request_error", "rechazada"),
    ],
)
def test_http_errors_become_explicit_answers(
    ws: Workspace, status: int, error_type: str, fragment: str
) -> None:
    body = {"type": "error", "error": {"type": error_type, "message": "boom"}}
    api = ScriptedAPI([(status, body)])
    ans = ask(ws, provider(api), "x")
    assert ans.stop == "error" and fragment in ans.answer
    assert ans.evidence == [] and len(api.requests) == 1  # no retry, no other model


def test_refusal_and_truncation(ws: Workspace) -> None:
    api = ScriptedAPI([(200, msg([text("Parcial sobre KH0777")], "refusal"))])
    ans = ask(ws, provider(api), "x")
    assert ans.stop == "refusal" and "KH0777" not in ans.answer
    api = ScriptedAPI([(200, msg([text("Respuesta a medias")], "max_tokens"))])
    ans = ask(ws, provider(api), "x")
    assert ans.stop == "max_tokens" and ans.detail and "truncada" in ans.detail


def test_reported_model_is_the_one_that_answered(ws: Workspace) -> None:
    api = ScriptedAPI([(200, msg([text("Hola.")], "end_turn", model="claude-opus-5-5-variant"))])
    ans = ask(ws, provider(api), "x")
    assert ans.model == MODEL and ans.models_used == ["claude-opus-5-5-variant"]


def test_endpoint_end_to_end_with_mocked_sdk(
    sample_db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    api = ScriptedAPI(
        [
            (200, msg([tool_use("t1", "search_khipus", {"query": "KH0002"})], "tool_use")),
            (200, msg([text("Encontré KH0002.")], "end_turn")),
        ]
    )
    monkeypatch.setattr(anthropic, "Anthropic", lambda **_: api.client())
    settings = Settings(
        data_dir=sample_db.parent, results_dir=tmp_path / "r", llm_provider="anthropic"
    )
    client = TestClient(create_app(settings))
    history = [{"role": "user", "content": "Hola"}, {"role": "assistant", "content": "Hola."}]
    body = client.post(
        "/api/assistant/ask", json={"question": "Busca KH0002", "history": history}
    ).json()
    assert body["provider"] == "anthropic", body
    assert body["models_used"] == [MODEL], body
    assert body["evidence"][0]["tool"] == "search_khipus"
    assert body["unsupported_references"] == []
    sent = api.requests[0]["messages"][0]["content"]
    assert "Conversación previa" in sent and "Busca KH0002" in sent
