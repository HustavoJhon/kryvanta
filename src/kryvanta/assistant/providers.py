"""LLM providers behind a small provider-neutral interface.

The agent loop (``assistant.agent``) only sees ``ProviderSession``: it sends a
user message, asks for a step, and returns tool results. Each provider keeps
its own native transcript, so provider-specific blocks (e.g. Anthropic
thinking blocks, which must be passed back unchanged) never leak into the
loop. Adding a provider means implementing ``Provider.start``.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Protocol

from kryvanta.assistant.tools import TOOLS, Tool

StopKind = Literal["end", "tool_calls", "max_tokens", "refusal", "error"]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    content: str
    is_error: bool = False


@dataclass
class Step:
    text: str
    tool_calls: list[ToolCall]
    stop: StopKind
    detail: str | None = None
    usage: dict[str, int] = field(default_factory=dict)


class ProviderSession(Protocol):
    def add_user(self, text: str) -> None: ...
    def step(self) -> Step: ...
    def add_tool_results(self, results: list[ToolResult]) -> None: ...


class Provider(Protocol):
    name: str
    model: str

    def start(self, system: str, tools: list[Tool]) -> ProviderSession: ...


# ---------------------------------------------------------------------------
# Anthropic (Claude) via the Messages API with a manual tool loop.


class AnthropicSession:
    def __init__(self, provider: AnthropicProvider, system: str, tools: list[Tool]) -> None:
        self.p = provider
        self.system = system
        self.tools = [
            {"name": t.name, "description": t.description, "input_schema": t.schema()}
            for t in tools
        ]
        self.messages: list[dict[str, Any]] = []

    def add_user(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})

    def add_tool_results(self, results: list[ToolResult]) -> None:
        # All results of one assistant turn go back in a single user message.
        self.messages.append(
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": r.call_id,
                        "content": r.content,
                        "is_error": r.is_error,
                    }
                    for r in results
                ],
            }
        )

    def step(self) -> Step:
        import anthropic

        try:
            response = self.p.client.beta.messages.create(
                model=self.p.model,
                max_tokens=self.p.max_tokens,
                system=self.system,
                tools=self.tools,
                messages=self.messages,
                output_config={"effort": self.p.effort},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.AuthenticationError:
            return Step("", [], "error", "Credenciales de Anthropic inválidas o ausentes.")
        except anthropic.RateLimitError:
            return Step("", [], "error", "Límite de uso de la API alcanzado; reintenta más tarde.")
        except anthropic.BadRequestError as exc:
            return Step("", [], "error", f"Petición rechazada por la API: {exc.message}")
        except anthropic.APIStatusError as exc:
            return Step("", [], "error", f"Error de la API ({exc.status_code}).")
        except anthropic.APIConnectionError:
            return Step("", [], "error", "No se pudo conectar con la API de Anthropic.")

        # Preserve the full content (thinking blocks included) for the next request.
        self.messages.append({"role": "assistant", "content": response.content})
        text = "".join(b.text for b in response.content if b.type == "text")
        calls = [
            ToolCall(b.id, b.name, dict(b.input)) for b in response.content if b.type == "tool_use"
        ]
        usage = {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }
        if response.stop_reason == "refusal":
            return Step(text, [], "refusal", "El modelo declinó responder.", usage)
        if response.stop_reason == "max_tokens":
            return Step(text, [], "max_tokens", "Respuesta truncada por límite de tokens.", usage)
        if calls:
            return Step(text, calls, "tool_calls", None, usage)
        return Step(text, [], "end", None, usage)


@dataclass
class AnthropicProvider:
    model: str = "claude-opus-5-5"
    effort: str = "medium"
    max_tokens: int = 16000
    name: str = "anthropic"
    _client: Any = None

    @property
    def client(self) -> Any:
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic()
        return self._client

    def start(self, system: str, tools: list[Tool]) -> AnthropicSession:
        return AnthropicSession(self, system, tools)


# ---------------------------------------------------------------------------
# Offline: no LLM. Deterministic routing to tools; answers show only evidence.

_KH = re.compile(r"\bKH\s?0*(\d{1,4})\b", re.IGNORECASE)


def _kh_codes(text: str) -> list[str]:
    return [f"KH{int(m):04d}" for m in _KH.findall(text)]


class OfflineSession:
    """Rule-based planner. It never paraphrases evidence into claims."""

    def __init__(self) -> None:
        self.question = ""
        self.planned = False
        self.results: list[tuple[ToolCall, ToolResult]] = []
        self._calls: dict[str, ToolCall] = {}

    def add_user(self, text: str) -> None:
        self.question = text
        self.planned = False
        self.results = []

    def add_tool_results(self, results: list[ToolResult]) -> None:
        for r in results:
            self.results.append((self._calls[r.call_id], r))

    def _plan(self) -> list[ToolCall]:
        q = self.question.lower()
        khs = _kh_codes(self.question)
        calls: list[tuple[str, dict[str, Any]]] = []
        if len(khs) >= 2 or ("compar" in q and len(khs) == 2):
            calls.append(("compare_khipus", {"a": khs[0], "b": khs[1]}))
        elif khs:
            kh = khs[0]
            if any(
                w in q for w in ("ranking", "candidat", "por qué", "porque", "huánuco", "huanuco")
            ):
                calls.append(("explain_candidate", {"kh": kh}))
            elif "simil" in q or "parec" in q:
                calls.append(("find_similar", {"kh": kh}))
            else:
                calls.append(("get_khipu", {"kh": kh}))
        elif any(w in q for w in ("ranking", "candidat", "huánuco", "huanuco")):
            calls.append(("get_ranking", {"top": 10}))
        elif m := re.search(r"\bE0?(\d)\b", self.question):
            exp = next((t for t in _experiment_ids() if t.startswith(f"E0{m.group(1)}")), None)
            if exp:
                calls.append(("get_experiment", {"experiment_id": exp}))
        elif "experiment" in q:
            calls.append(("list_experiments", {}))
        else:
            calls.append(("corpus_summary", {}))
        out = [ToolCall(f"off{i}", n, a) for i, (n, a) in enumerate(calls)]
        self._calls = {c.id: c for c in out}
        return out

    def step(self) -> Step:
        if not self.planned:
            self.planned = True
            return Step("", self._plan(), "tool_calls")
        lines = [
            "**Modo sin LLM.** Muestro la evidencia que devuelve el sistema, sin interpretarla.",
            "Configura un proveedor LLM para obtener explicaciones redactadas.",
            "",
        ]
        for call, res in self.results:
            lines.append(f"### Evidencia: `{call.name}`")
            data = json.loads(res.content)
            for key in ("observed", "derived", "statistical", "model", "caveats", "error"):
                if key in data:
                    label = {
                        "observed": "Datos observados",
                        "derived": "Resultados derivados",
                        "statistical": "Resultados estadísticos",
                        "model": "Salida del modelo hipotético",
                        "caveats": "Limitaciones",
                        "error": "Error",
                    }[key]
                    body = json.dumps(data[key], ensure_ascii=False, indent=1, default=str)
                    if len(body) > 2500:
                        body = body[:2500] + "\n… (truncado; ver la evidencia completa)"
                    lines += [f"**{label}**", "```json", body, "```"]
        return Step("\n".join(lines), [], "end")


def _experiment_ids() -> list[str]:
    from kryvanta.experiments.registry import all_specs

    return [s.id for s in all_specs()]


@dataclass
class OfflineProvider:
    name: str = "offline"
    model: str = "reglas-deterministas"

    def start(self, system: str, tools: list[Tool]) -> OfflineSession:
        return OfflineSession()


# ---------------------------------------------------------------------------


def anthropic_credentials_available() -> bool:
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    return (Path.home() / ".config" / "anthropic").is_dir()


def make_provider(kind: str, model: str | None = None, effort: str = "medium") -> Provider:
    if kind == "auto":
        kind = "anthropic" if anthropic_credentials_available() else "offline"
    if kind == "anthropic":
        return AnthropicProvider(model=model or "claude-opus-5-5", effort=effort)
    if kind == "offline":
        return OfflineProvider()
    raise ValueError(f"Unknown LLM provider {kind!r}")


__all__ = [
    "TOOLS",
    "Provider",
    "ProviderSession",
    "Step",
    "ToolCall",
    "ToolResult",
    "make_provider",
]
