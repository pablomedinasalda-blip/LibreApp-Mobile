"""Recorrido de listados paginados de la API (para desplegables y cálculos)."""

from typing import Awaitable, Callable, TypeVar

import config
from models import PaginatedResult

T = TypeVar("T")


async def fetch_all(fetch_page: Callable[..., Awaitable[PaginatedResult[T]]], **params) -> list[T]:
    """Llama a ``fetch_page(page=n, per_page=100, **params)`` hasta la última página."""
    items: list[T] = []
    page = 1
    while True:
        result = await fetch_page(page=page, per_page=config.MAX_PER_PAGE, **params)
        items.extend(result.items)
        if not result.has_next:
            return items
        page += 1
