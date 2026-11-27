"""FastAPI dependencies."""

from __future__ import annotations

import threading
from typing import Annotated, cast

from fastapi import Depends, Request

from kryvanta.config import Settings
from kryvanta.services.workspace import Workspace

_lock = threading.Lock()


def settings_dep(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def workspace_dep(request: Request) -> Workspace:
    """One lazily created workspace per app; raises 503 if data is not configured."""
    state = request.app.state
    ws = getattr(state, "workspace", None)
    if ws is None:
        with _lock:
            ws = getattr(state, "workspace", None)
            if ws is None:
                ws = Workspace.from_settings(state.settings)
                state.workspace = ws
    return cast(Workspace, ws)


SettingsDep = Annotated[Settings, Depends(settings_dep)]
WorkspaceDep = Annotated[Workspace, Depends(workspace_dep)]
