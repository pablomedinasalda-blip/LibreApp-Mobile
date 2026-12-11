
"""Préstamos: listado, operaciones, eventos y reportes."""

from __future__ import annotations

from datetime import date
from typing import Optional

from models import Loan, LoanEvent, PaginatedResult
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
        search: Optional[str] = None,
        category_id: Optional[int] = None,
        date_field: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        sort: Optional[str] = None,
        direction: Optional[str] = None,
    ) -> PaginatedResult[Loan]:
        """Todos los filtros se aplican en el servidor."""

        payload = await self.client.get(
            "/loans",
            params={
                "page": page,
                "per_page": per_page,
                "user_id": user_id,
                "book_id": book_id,
                "status": status,
                "search": search,
                "category_id": category_id,
                "date_field": date_field if (date_from or date_to) else None,
                "date_from": date_from.isoformat() if date_from else None,
                "date_to": date_to.isoformat() if date_to else None,
                "sort": sort,
                "direction": direction,
            },
        )

        return PaginatedResult.from_json(payload, Loan.from_json)

    async def get(self, loan_id: int) -> Loan:
        payload = await self.client.get(f"/loans/{loan_id}")
        return Loan.from_json(payload["data"])

    async def events(self, loan_id: int) -> list[LoanEvent]:
        payload = await self.client.get(f"/loans/{loan_id}/events")

        return [
            LoanEvent.from_json(item)
            for item in payload.get("data", [])
        ]

    async def create(
        self,
        book_id: int,
        notes: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Loan:
        """Crea una solicitud de préstamo con idempotencia opcional."""

        headers = None

        if idempotency_key:
            headers = {"Idempotency-Key": idempotency_key}

        payload = await self.client.post(
            "/loans",
            json={
                "book_id": book_id,
                "notes": notes,
            },
            headers=headers,
        )

        return Loan.from_json(payload["data"])

    async def update_notes(
        self,
        loan_id: int,
        notes: Optional[str],
    ) -> Loan:
        """Actualiza las notas de una solicitud pendiente."""

        payload = await self.client.patch(
            f"/loans/{loan_id}",
            json={"notes": notes},
        )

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

    async def download_excel(
        self,
        filters: Optional[dict] = None,
    ) -> tuple[bytes, str]:
        """Descarga el reporte Excel de préstamos."""

        return await self.client.download(
            "/reports/loans/excel",
            params=filters or {},
        )

    async def download_pdf(
        self,
        filters: Optional[dict] = None,
    ) -> tuple[bytes, str]:
        """Descarga el reporte PDF de préstamos."""

        return await self.client.download(
            "/reports/loans/pdf",
            params=filters or {},
        )
