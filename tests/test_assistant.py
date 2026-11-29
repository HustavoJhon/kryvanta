"""Assistant tests. The Anthropic client is faked: no network, no cost."""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from kryvanta.api.app import create_app
from kryvanta.assistant.agent import SYSTEM_PROMPT, ask
from kryvanta.assistant.providers import AnthropicProvider, OfflineProvider, make_provider
from kryvanta.assistant.tools import TOOLS, run_tool
from kryvanta.config import Settings
from kryvanta.services.workspace import Workspace


@pytest.fixture
def ws(sample_db: Path, tmp_path: Path) -> Workspace:
    return Workspace(sample_db, tmp_path / "results")


def test_tool_schemas_are_closed() -> None:
    for t in TOOLS.values():
        s = t.schema()
        assert s["type"] == "object" and s["additionalProperties"] is False


def test_run_tool_reports_errors(ws: Workspace) -> None:
    out, err = run_tool(ws, "get_khipu", {"kh": "KH9999"})
    assert err and "error" in json.loads(out)
    out, err = run_tool(ws, "get_khipu", {})
    assert err and json.loads(out)["error"] == "Argumentos inválidos"
    out, err = run_tool(ws, "nope", {})
    assert err


def test_get_khipu_labels_evidence(ws: Workspace) -> None:
    out, err = run_tool(ws, "get_khipu", {"kh": "KH0001"})
    data = json.loads(out)
    assert not err
    assert {"observed", "derived", "caveats"} <= set(data)
    values = [c["value"] for c in data["observed"]["cords"]]
    assert None in values  # NULL stays NULL


def test_offline_provider_routes_and_shows_evidence(ws: Workspace) -> None:
    ans = ask(ws, OfflineProvider(), "¿Qué datos hay de KH0001?")
    assert ans.stop == "end" and ans.models_used == ["reglas-deterministas"]
    assert ans.evidence[0].tool == "get_khipu"
    assert "Datos observados" in ans.answer
    cmp_ = ask(ws, OfflineProvider(), "Compara KH0001 y KH0002")
    assert cmp_.evidence[0].tool == "compare_khipus"


# ---- fake Anthropic client --------------------------------------------------


def _block(**kw: Any) -> SimpleNamespace:
    return SimpleNamespace(**kw)


class FakeMessages:
    def __init__(self, script: list[SimpleNamespace]) -> None:
        self.script = script
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})
        return self.script.pop(0)


def _resp(
    content: list[SimpleNamespace], stop: str, model: str = "claude-opus-5-5"
) -> SimpleNamespace:
    return SimpleNamespace(
        content=content,
        stop_reason=stop,
        model=model,
        usage=SimpleNamespace(input_tokens=10, output_tokens=5),
    )


def _fake_provider(script: list[SimpleNamespace]) -> tuple[AnthropicProvider, FakeMessages]:
    msgs = FakeMessages(script)
    client = SimpleNamespace(messages=msgs)
    return AnthropicProvider(_client=client), msgs


def test_anthropic_loop_executes_tools_and_preserves_content(ws: Workspace) -> None:
    thinking = _block(type="thinking", thinking="", signature="sig")
    tool_use = _block(type="tool_use", id="tu1", name="get_khipu", input={"kh": "KH0001"})
    provider, msgs = _fake_provider(
        [
            _resp([thinking, tool_use], "tool_use"),
            _resp([_block(type="text", text="**Datos observados**: 6 cuerdas.")], "end_turn"),
        ]
    )
    ans = ask(ws, provider, "Describe KH0001")
    assert ans.stop == "end" and "6 cuerdas" in ans.answer
    assert ans.evidence[0].tool == "get_khipu" and not ans.evidence[0].is_error
    first, second = msgs.calls
    assert first["model"] == "claude-opus-5-5"
    assert first["system"] == SYSTEM_PROMPT
    assert "fallbacks" not in first and "betas" not in first  # no silent model fallback
    assert "thinking" not in first  # adaptive thinking by omission on Opus 5.5
    # assistant content (with thinking block) is passed back unchanged
    assert second["messages"][1] == {"role": "assistant", "content": [thinking, tool_use]}
    results = second["messages"][2]["content"]
    assert results[0]["tool_use_id"] == "tu1" and results[0]["is_error"] is False
    assert ans.usage == {"input_tokens": 20, "output_tokens": 10}
    assert ans.models_used == ["claude-opus-5-5"]


def test_anthropic_refusal_shows_no_partial_text(ws: Workspace) -> None:
    partial = _block(type="text", text="Según mis datos, KH9999 es el censo de Huánuco")
    provider, msgs = _fake_provider([_resp([partial], "refusal")])
    ans = ask(ws, provider, "x")
    assert ans.stop == "refusal"
    assert "KH9999" not in ans.answer and "declinó" in ans.answer
    assert len(msgs.calls) == 1  # no retry with another model


def test_anthropic_empty_response(ws: Workspace) -> None:
    provider, _ = _fake_provider([_resp([_block(type="text", text="  ")], "end_turn")])
    ans = ask(ws, provider, "x")
    assert ans.stop == "empty" and "vacía" in ans.answer


def test_missing_credentials_reported(ws: Workspace) -> None:
    import anthropic

    class NoCreds(AnthropicProvider):
        @property
        def client(self) -> Any:
            raise anthropic.AnthropicError("no credentials")

    ans = ask(ws, NoCreds(), "x")
    assert ans.stop == "error" and "credenciales" in ans.answer
    assert ans.evidence == []


def test_other_client_failures_are_not_blamed_on_credentials(ws: Workspace) -> None:
    class Broken(AnthropicProvider):
        @property
        def client(self) -> Any:
            raise RuntimeError("misconfigured")

    ans = ask(ws, Broken(), "x")
    assert ans.stop == "error" and "credenciales" not in ans.answer
    assert "RuntimeError" in ans.answer


@pytest.mark.parametrize("kind", ["auth", "rate", "connection", "server"])
def test_api_errors_are_reported(ws: Workspace, kind: str) -> None:
    import anthropic
    import httpx2

    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")

    def raise_(**_: Any) -> None:
        if kind == "connection":
            raise anthropic.APIConnectionError(request=req)
        status = {"auth": 401, "rate": 429, "server": 500}[kind]
        cls = {
            "auth": anthropic.AuthenticationError,
            "rate": anthropic.RateLimitError,
            "server": anthropic.InternalServerError,
        }[kind]
        raise cls("boom", response=httpx2.Response(status, request=req), body=None)

    client = SimpleNamespace(messages=SimpleNamespace(create=raise_))
    ans = ask(ws, AnthropicProvider(_client=client), "x")
    assert ans.stop == "error" and ans.answer and ans.evidence == []


def test_unsupported_references_are_flagged(ws: Workspace) -> None:
    tool_use = _block(type="tool_use", id="tu1", name="get_khipu", input={"kh": "KH0001"})
    final = _block(type="text", text="KH0001 tiene 6 cuerdas; KH0777 es parecido.")
    provider, _ = _fake_provider([_resp([tool_use], "tool_use"), _resp([final], "end_turn")])
    ans = ask(ws, provider, "x")
    assert ans.unsupported_references == ["KH0777"]
    assert "no respaldados" in ans.answer


def test_anthropic_max_steps(ws: Workspace) -> None:
    loop = [
        _resp([_block(type="tool_use", id=f"t{i}", name="corpus_summary", input={})], "tool_use")
        for i in range(3)
    ]
    provider, _ = _fake_provider(loop)
    ans = ask(ws, provider, "x", max_steps=3)
    assert ans.stop == "max_steps" and len(ans.evidence) == 3


def test_make_provider(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    assert make_provider("auto").name == "offline"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert make_provider("auto").name == "anthropic"
    with pytest.raises(ValueError):
        make_provider("nope")


def test_assistant_endpoints(sample_db: Path, tmp_path: Path) -> None:
    settings = Settings(
        data_dir=sample_db.parent, results_dir=tmp_path / "r", llm_provider="offline"
    )
    c = TestClient(create_app(settings))
    st = c.get("/api/assistant/status").json()
    assert st["active"] == "offline" and len(st["tools"]) == len(TOOLS)
    r = c.post("/api/assistant/ask", json={"question": "Resumen del corpus"}).json()
    assert r["evidence"][0]["tool"] == "corpus_summary"
    assert c.post("/api/assistant/ask", json={"question": ""}).status_code == 422


def test_get_ranking_carries_recorded_verdict(ws: Workspace) -> None:
    import time

    from kryvanta.experiments.runner import run_experiment

    for _ in range(400):  # ranking computes in the background on first request
        out, err = run_tool(ws, "get_ranking", {"top": 3})
        if not err:
            break
        time.sleep(0.05)
    data = json.loads(out)
    assert data["statistical"]["specificity_verdict_E07"] == "E07 sin ejecutar"
    run_experiment(
        ws, "E07_huanuco_ranking", {"n_resamples": 9, "n_decoys": 49, "robustness_seed": None}
    )
    data = json.loads(run_tool(ws, "get_ranking", {"top": 3})[0])
    verdict = data["statistical"]["specificity_verdict_E07"]
    assert verdict["verdict"] in {"specific", "insufficient_evidence"}
    assert "run_id" in verdict
