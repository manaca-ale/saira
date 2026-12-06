"""Resumo das câmeras para consulta de campo, sem consultar o dispositivo."""
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.dialects import postgresql

from app.core.config import settings


@pytest.mark.asyncio
async def test_field_status_distinguishes_disabled_stale_and_offline(client):
    browser, db = client
    recent = datetime.now(timezone.utc) - timedelta(seconds=1)
    stale = recent - timedelta(minutes=2 * settings.CAMERA_OFFLINE_CHECK_INTERVAL_MINUTES + 1)
    rows = [
        (1, "Pi sem foto recente", "Bairro Modelo", "RPA 1", True, recent, True),
        (2, "Sem comunicação", None, None, True, recent, False),
        (3, "Pausada", None, None, False, recent, True),
        (4, "Monitor atrasado", None, None, True, stale, False),
        (5, "Sem checagem", None, None, True, None, None),
    ]
    result = MagicMock()
    result.__iter__.return_value = iter(rows)
    db.execute.return_value = result

    response = await browser.get("/api/v1/cameras/status")
    assert response.status_code == 200
    summary = response.json()
    assert len(summary) == 5
    assert [row["state"] for row in summary] == ["online", "offline", "paused", "unknown", "unknown"]
    assert set(summary[0]) == {"id", "name", "bairro", "rpa", "state", "checked_at"}
    assert datetime.fromisoformat(summary[0]["checked_at"]) == recent
    assert summary[4]["checked_at"] is None

    db.execute.assert_awaited_once()
    query = str(db.execute.await_args.args[0].compile(dialect=postgresql.dialect()))
    assert "LEFT OUTER JOIN LATERAL" in query
    assert "camera_heartbeats.camera_id = cameras.id" in query
    assert "FROM camera_heartbeats, cameras" not in query
    assert "ORDER BY camera_heartbeats.checked_at DESC" in query


@pytest.mark.asyncio
async def test_field_status_requires_authentication():
    from fastapi import FastAPI
    from app.api.deps import get_db
    from app.api.v1.endpoints.cameras import router

    app = FastAPI()
    app.include_router(router)

    async def unused_db():
        yield MagicMock()

    app.dependency_overrides[get_db] = unused_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as browser:
        response = await browser.get("/status")
    assert response.status_code == 401
