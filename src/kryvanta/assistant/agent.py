"""Provider-neutral agent loop with an evidence trail.

The loop runs until the provider stops calling tools or ``max_steps`` is hit.
Every tool call and its raw result is returned to the caller as ``evidence``,
so the UI can show exactly what the answer was based on.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any

from kryvanta.assistant.providers import Provider, ToolResult
from kryvanta.assistant.tools import TOOLS, run_tool
from kryvanta.services.workspace import Workspace

SYSTEM_PROMPT = """\
Eres el asistente de investigación de KRYVANTA, una plataforma de análisis \
computacional de quipus (khipus) basada en el Open Khipu Repository.

Responde en español y sólo con información que obtengas de las herramientas. \
No uses conocimiento externo sobre quipus concretos, no inventes valores y no \
completes datos ausentes: un valor NULL no es cero. Si las herramientas no \
contienen la respuesta, dilo.

Organiza la respuesta con estas secciones (omite las vacías):
- **Datos observados**: lo que consta en el dataset.
- **Resultados derivados y estadísticos**: cálculos del sistema, con p y q cuando existan.
- **Inferencia**: lo que esos resultados permiten concluir y con qué fuerza.
- **Especulación**: hipótesis plausibles que los datos NO demuestran, señaladas como tales.
- **Limitaciones**: datos incompletos, parámetros sin verificar, tamaños pequeños.

Una coincidencia estadística o un buen puesto en el ranking nunca es un \
desciframiento ni una identificación. En el modelo de Huánuco los valores \
de los bloques están confirmados por las bases, pero su localización en un quipu \
y los pesos son interpretaciones. Cita los códigos KH y los ids de \
experimento en los que te basas. Sé conciso.\
"""


@dataclass
class EvidenceItem:
    tool: str
    arguments: dict[str, Any]
    result: Any
    is_error: bool


@dataclass
class AssistantAnswer:
    answer: str
    provider: str
    model: str  # configured model
    stop: str
    detail: str | None
    evidence: list[EvidenceItem] = field(default_factory=list)
    steps: int = 0
    duration_s: float = 0.0
    usage: dict[str, int] = field(default_factory=dict)
    models_used: list[str] = field(default_factory=list)  # models that actually answered
    unsupported_references: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_KH_REF = re.compile(r"\bKH\d{4}\b")
NO_TEXT_STOPS = {"refusal", "error", "empty"}


def unsupported_references(answer: str, evidence: list[EvidenceItem]) -> list[str]:
    """KH codes cited in the answer that never appear in the tool evidence."""
    blob = json.dumps([(e.arguments, e.result) for e in evidence], ensure_ascii=False)
    seen = set(_KH_REF.findall(blob))
    return sorted({k for k in _KH_REF.findall(answer) if k not in seen})


def ask(
    ws: Workspace,
    provider: Provider,
    question: str,
    history: list[dict[str, str]] | None = None,
    max_steps: int = 8,
) -> AssistantAnswer:
    t0 = time.perf_counter()
    session = provider.start(SYSTEM_PROMPT, list(TOOLS.values()))
    context = ""
    if history:
        recent = history[-6:]
        context = "Conversación previa (sólo contexto):\n" + "\n".join(
            f"{m['role']}: {m['content'][:800]}" for m in recent
        )
        context += "\n\nPregunta actual:\n"
    session.add_user(context + question)

    evidence: list[EvidenceItem] = []
    usage: dict[str, int] = {}
    texts: list[str] = []
    models: list[str] = []
    for step_n in range(1, max_steps + 1):
        step = session.step()
        for k, v in step.usage.items():
            usage[k] = usage.get(k, 0) + v
        if step.model and step.model not in models:
            models.append(step.model)
        if step.text:
            texts.append(step.text)
        if step.stop != "tool_calls":
            # On refusal, error or empty output never surface partial model text.
            text = (
                (step.detail or "")
                if step.stop in NO_TEXT_STOPS
                else (texts[-1] if texts else (step.detail or ""))
            )
            unsupported = unsupported_references(text, evidence)
            if unsupported:
                text += (
                    "\n\n> **Aviso:** la respuesta menciona registros que no aparecen en la "
                    f"evidencia consultada: {', '.join(unsupported)}. Trátalos como no respaldados."
                )
            return AssistantAnswer(
                answer=text,
                provider=provider.name,
                model=provider.model,
                stop=step.stop,
                detail=step.detail,
                evidence=evidence,
                steps=step_n,
                duration_s=round(time.perf_counter() - t0, 2),
                usage=usage,
                models_used=models,
                unsupported_references=unsupported,
            )
        results = []
        for call in step.tool_calls:
            content, is_error = run_tool(ws, call.name, call.arguments)
            results.append(ToolResult(call.id, content, is_error))
            evidence.append(EvidenceItem(call.name, call.arguments, json.loads(content), is_error))
        session.add_tool_results(results)
    return AssistantAnswer(
        answer=texts[-1] if texts else "",
        provider=provider.name,
        model=provider.model,
        stop="max_steps",
        detail=f"Se alcanzó el máximo de {max_steps} pasos de herramientas.",
        evidence=evidence,
        steps=max_steps,
        duration_s=round(time.perf_counter() - t0, 2),
        usage=usage,
        models_used=models,
    )
