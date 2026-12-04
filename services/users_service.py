"""Usuarios: GET /users (solo administrador)."""

from __future__ import annotations

from typing import Optional

from models import PaginatedResult, User
from services.api_client import ApiClient
from services.pagination import fetch_all


class UsersService:
    def __init__(self, client: ApiClient):
        self.client = client

    async def list(
        self, page: int = 1, per_page: Optional[int] = None, search: Optional[str] = None, role: Optional[str] = None
    ) -> PaginatedResult[User]:
        payload = await self.client.get("/users", params={"page": page, "per_page": per_page, "search": search, "role": role})
        return PaginatedResult.from_json(payload, User.from_json)

    async def list_all(self, role: Optional[str] = None) -> list[User]:
        return await fetch_all(self.list, role=role)
