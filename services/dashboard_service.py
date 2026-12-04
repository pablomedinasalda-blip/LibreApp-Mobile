"""Indicadores generales: GET /resumen."""

from models import Summary
from services.api_client import ApiClient


class DashboardService:
    def __init__(self, client: ApiClient):
        self.client = client

    async def summary(self) -> Summary:
        payload = await self.client.get("/resumen")
        return Summary.from_json(payload["data"])
