"""Aszinkron Render API kliens az adatbázis-állapot ellenőrzéséhez."""

import logging
from typing import Any
import httpx

logger = logging.getLogger(__name__)

RENDER_API_BASE = "https://api.render.com/v1"


class RenderClient:
    """Aszinkron HTTP kliens a Render API-hoz."""

    def __init__(self, api_key: str, timeout: float = 15.0) -> None:
        self.api_key = api_key
        self.timeout = timeout
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    async def get_postgres_status(self, postgres_id: str) -> dict[str, Any]:
        """Aszinkron módon lekéri a PostgreSQL példány állapotát."""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{RENDER_API_BASE}/postgres/{postgres_id}",
                headers=self.headers,
            )
            resp.raise_for_status()
            return resp.json()

    async def update_service_env_var(
        self, service_id: str, key: str, value: str
    ) -> dict[str, Any]:
        """Frissít egy környezeti változót a Render webszolgáltatáson."""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.put(
                f"{RENDER_API_BASE}/services/{service_id}/env-vars/{key}",
                headers=self.headers,
                json={"value": value},
            )
            resp.raise_for_status()
            return resp.json()

    async def trigger_deploy(self, service_id: str) -> dict[str, Any]:
        """Újradeployolást indít a Render webszolgáltatáson."""
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{RENDER_API_BASE}/services/{service_id}/deploys",
                headers=self.headers,
                json={"clearCache": "do_not_clear"},
            )
            resp.raise_for_status()
            return resp.json()