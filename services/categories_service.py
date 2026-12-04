"""Categorías: /categories y /categories/{id}."""

from __future__ import annotations

from typing import Any, Optional

import config
from models import Category, PaginatedResult
from services.api_client import ApiClient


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
        """Recorre todas las páginas; útil para llenar un Dropdown."""
        categories: list[Category] = []
        page = 1
        while True:
            result = await self.list(page=page, per_page=config.MAX_PER_PAGE)
            categories.extend(result.items)
            if not result.has_next:
                return categories
            page += 1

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
