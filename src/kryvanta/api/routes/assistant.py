"""Research assistant endpoint."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from kryvanta.api.deps import SettingsDep, WorkspaceDep
from kryvanta.assistant.agent import ask
from kryvanta.assistant.providers import anthropic_credentials_available, make_provider
from kryvanta.assistant.tools import TOOLS

router = APIRouter(prefix="/assistant", tags=["assistant"])


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=20_000)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4_000)
    history: list[Turn] = Field(default_factory=list, max_length=20)
    provider: Literal["auto", "anthropic", "offline"] | None = None


@router.get("/status")
def status(settings: SettingsDep) -> dict[str, Any]:
    provider = make_provider(settings.llm_provider, settings.llm_model, settings.llm_effort)
    return {
        "configured": settings.llm_provider,
        "active": provider.name,
        "model": provider.model,
        "anthropic_credentials": anthropic_credentials_available(),
        "tools": [{"name": t.name, "description": t.description} for t in TOOLS.values()],
    }


@router.post("/ask")
def ask_question(body: AskRequest, ws: WorkspaceDep, settings: SettingsDep) -> dict[str, Any]:
    provider = make_provider(
        body.provider or settings.llm_provider, settings.llm_model, settings.llm_effort
    )
    answer = ask(ws, provider, body.question, [t.model_dump() for t in body.history])
    return answer.to_dict()
