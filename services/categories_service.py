"""Categorías: /categories y /categories/{id}."""

from __future__ import annotations

from typing import Any, Optional

from models import Category, PaginatedResult
from services.api_client import ApiClient
from services.pagination import fetch_all


class CategoriesService:
    def __init__(self, client: ApiClient):
        self.client = client

    async def list(
        self,
        page: int = 1,
        per_page: Optional[int] = None,
        search: Optional[str] = None,
    ) -> PaginatedResult[Category]:
        payload = await self.client.get(
            "/categories",
            params={"page": page, "per_page": per_page, "search": search},
        )
        return PaginatedResult.from_json(payload, Category.from_json)

    async def list_all(self) -> list[Category]:
        """Todas las categorías (recorre las páginas); útil para un Dropdown."""
        return await fetch_all(self.list)

    async def get(self, category_id: int) -> Category:
        payload = await self.client.get(f"/categories/{category_id}")
        return Category.from_json(payload["data"])

    async def create(self, data: dict[str, Any]) -> Category:
        payload = await self.client.post("/categories", json=data)
        return Category.from_json(payload["data"])

    async def update(self, category_id: int, data: dict[str, Any]) -> Category:
        payload = await self.client.patch(f"/categories/{category_id}", json=data)
        return Category.from_json(payload["data"])

    async def delete(self, category_id: int) -> str:
        payload = await self.client.delete(f"/categories/{category_id}")
        return payload.get("message", "")
