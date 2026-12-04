"""Préstamos: /loans, /loans/{id} y operaciones approve/reject/return."""

from __future__ import annotations

from typing import Optional

from models import Loan, PaginatedResult
from services.api_client import ApiClient


class LoansService:
    def __init__(self, client: ApiClient):
        self.client = client

    async def list(
        self,
        page: int = 1,
        per_page: Optional[int] = None,
        user_id: Optional[int] = None,
        book_id: Optional[int] = None,
        status: Optional[str] = None,
    ) -> PaginatedResult[Loan]:
        payload = await self.client.get(
            "/loans",
            params={
                "page": page,
                "per_page": per_page,
                "user_id": user_id,
                "book_id": book_id,
                "status": status,
            },
        )
        return PaginatedResult.from_json(payload, Loan.from_json)

    async def get(self, loan_id: int) -> Loan:
        payload = await self.client.get(f"/loans/{loan_id}")
        return Loan.from_json(payload["data"])

    async def create(self, book_id: int, notes: Optional[str] = None) -> Loan:
        payload = await self.client.post("/loans", json={"book_id": book_id, "notes": notes})
        return Loan.from_json(payload["data"])

    async def update_notes(self, loan_id: int, notes: Optional[str]) -> Loan:
        """La API solo permite actualizar ``notes`` de solicitudes pendientes."""
        payload = await self.client.patch(f"/loans/{loan_id}", json={"notes": notes})
        return Loan.from_json(payload["data"])

    async def delete(self, loan_id: int) -> str:
        payload = await self.client.delete(f"/loans/{loan_id}")
        return payload.get("message", "")

    async def approve(self, loan_id: int) -> Loan:
        payload = await self.client.post(f"/loans/{loan_id}/approve")
        return Loan.from_json(payload["data"])

    async def reject(self, loan_id: int) -> Loan:
        payload = await self.client.post(f"/loans/{loan_id}/reject")
        return Loan.from_json(payload["data"])

    async def return_book(self, loan_id: int) -> Loan:
        payload = await self.client.post(f"/loans/{loan_id}/return")
        return Loan.from_json(payload["data"])
