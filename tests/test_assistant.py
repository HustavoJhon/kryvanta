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
    assert ans.stop == "end"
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


def _resp(content: list[SimpleNamespace], stop: str) -> SimpleNamespace:
    return SimpleNamespace(
        content=content,
        stop_reason=stop,
        usage=SimpleNamespace(input_tokens=10, output_tokens=5),
    )


def _fake_provider(script: list[SimpleNamespace]) -> tuple[AnthropicProvider, FakeMessages]:
    msgs = FakeMessages(script)
    client = SimpleNamespace(beta=SimpleNamespace(messages=msgs))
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
    assert first["fallbacks"] == "default"
    assert "thinking" not in first  # adaptive thinking by omission on Opus 5.5
    # assistant content (with thinking block) is passed back unchanged
    assert second["messages"][1] == {"role": "assistant", "content": [thinking, tool_use]}
    results = second["messages"][2]["content"]
    assert results[0]["tool_use_id"] == "tu1" and results[0]["is_error"] is False
    assert ans.usage == {"input_tokens": 20, "output_tokens": 10}


def test_anthropic_refusal_and_max_steps(ws: Workspace) -> None:
    provider, _ = _fake_provider([_resp([], "refusal")])
    assert ask(ws, provider, "x").stop == "refusal"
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
