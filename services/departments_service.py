"""Departamentos de Colombia a través del backend: GET /departamentos.

La app no consume API Colombia directamente; usa el endpoint de LibreApp.
"""

from __future__ import annotations

from models import Department
from services.api_client import ApiClient


class DepartmentsService:
    def __init__(self, client: ApiClient):
        self.client = client

    async def list(self) -> list[Department]:
        payload = await self.client.get("/departamentos")
        return [Department.from_json(item) for item in payload.get("data", [])]
