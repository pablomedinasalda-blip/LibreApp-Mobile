"""Autores: /authors y /authors/{id}."""

from __future__ import annotations

from typing import Any, Optional

from models import Author, PaginatedResult
from services.api_client import ApiClient
from services.pagination import fetch_all


class AuthorsService:
    def __init__(self, client: ApiClient):
        self.client = client

    async def list(self, page: int = 1, per_page: Optional[int] = None, search: Optional[str] = None) -> PaginatedResult[Author]:
        payload = await self.client.get("/authors", params={"page": page, "per_page": per_page, "search": search})
        return PaginatedResult.from_json(payload, Author.from_json)

    async def list_all(self) -> list[Author]:
        return await fetch_all(self.list)

    async def get(self, author_id: int) -> Author:
        return Author.from_json((await self.client.get(f"/authors/{author_id}"))["data"])

    async def create(self, data: dict[str, Any]) -> Author:
        return Author.from_json((await self.client.post("/authors", json=data))["data"])

    async def update(self, author_id: int, data: dict[str, Any]) -> Author:
        return Author.from_json((await self.client.patch(f"/authors/{author_id}", json=data))["data"])

    async def delete(self, author_id: int) -> str:
        return (await self.client.delete(f"/authors/{author_id}")).get("message", "")
