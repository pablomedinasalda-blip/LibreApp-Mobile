"""Libros: /books y /books/{id}."""

from __future__ import annotations

from typing import Any, Optional

from models import Book, PaginatedResult
from services.api_client import ApiClient


class BooksService:
    def __init__(self, client: ApiClient):
        self.client = client

    async def list(
        self,
        page: int = 1,
        per_page: Optional[int] = None,
        search: Optional[str] = None,
        category_id: Optional[int] = None,
        author_id: Optional[int] = None,
        active: Optional[bool] = None,
        available: Optional[bool] = None,
    ) -> PaginatedResult[Book]:
        payload = await self.client.get(
            "/books",
            params={
                "page": page,
                "per_page": per_page,
                "search": search,
                "category_id": category_id,
                "author_id": author_id,
                "active": active,
                "available": available,
            },
        )
        return PaginatedResult.from_json(payload, Book.from_json)

    async def get(self, book_id: int) -> Book:
        payload = await self.client.get(f"/books/{book_id}")
        return Book.from_json(payload["data"])

    async def create(self, data: dict[str, Any]) -> Book:
        payload = await self.client.post("/books", json=data)
        return Book.from_json(payload["data"])

    async def update(self, book_id: int, data: dict[str, Any]) -> Book:
        payload = await self.client.patch(f"/books/{book_id}", json=data)
        return Book.from_json(payload["data"])

    async def delete(self, book_id: int) -> str:
        payload = await self.client.delete(f"/books/{book_id}")
        return payload.get("message", "")
