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
        sort: Optional[str] = None,
        direction: Optional[str] = None,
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
                "sort": sort,
                "direction": direction,
            },
        )
        return PaginatedResult.from_json(payload, Book.from_json)

    async def get(self, book_id: int) -> Book:
        payload = await self.client.get(f"/books/{book_id}")
        return Book.from_json(payload["data"])

    async def create(self, data: dict[str, Any], cover: Optional[tuple[str, bytes, str]] = None) -> Book:
        """``cover`` = (nombre, bytes, tipo MIME). Con portada se envía multipart."""
        if cover:
            payload = await self.client.post("/books", data=_form(data), files={"cover_image": cover})
        else:
            payload = await self.client.post("/books", json=data)
        return Book.from_json(payload["data"])

    async def update(self, book_id: int, data: dict[str, Any], cover: Optional[tuple[str, bytes, str]] = None) -> Book:
        if cover:
            # PHP no procesa multipart en PATCH: se envía POST con _method=PATCH.
            payload = await self.client.post(
                f"/books/{book_id}", data={**_form(data), "_method": "PATCH"}, files={"cover_image": cover}
            )
        else:
            payload = await self.client.patch(f"/books/{book_id}", json=data)
        return Book.from_json(payload["data"])

    async def delete(self, book_id: int) -> str:
        payload = await self.client.delete(f"/books/{book_id}")
        return payload.get("message", "")


def _form(data: dict[str, Any]) -> dict[str, str]:
    """Campos de formulario multipart: booleanos como 1/0 y sin valores nulos."""
    form = {}
    for key, value in data.items():
        if value is None:
            continue
        form[key] = str(int(value)) if isinstance(value, bool) else str(value)
    return form
