"""Modelos de datos según los Resources de la API LibreApp v1.

Los campos corresponden a BookResource, CategoryResource, LoanResource y a las
respuestas de AuthController, SummaryController y DepartmentController.
"""

from dataclasses import dataclass, field
from typing import Any, Generic, Optional, TypeVar

ROLE_ADMIN = "admin"
ROLE_READER = "reader"

LOAN_STATUSES = ("pending", "active", "overdue", "returned", "rejected")


@dataclass
class User:
    id: int
    name: str
    email: Optional[str] = None
    role: str = ROLE_READER
    loans_count: Optional[int] = None

    @property
    def is_admin(self) -> bool:
        return self.role == ROLE_ADMIN

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "User":
        return cls(
            id=data["id"],
            name=data["name"],
            email=data.get("email"),
            role=data.get("role", ROLE_READER),
            loans_count=data.get("loans_count"),
        )


@dataclass
class AuthorRef:
    id: int
    name: str

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "AuthorRef":
        return cls(id=data["id"], name=data["name"])


@dataclass
class Author:
    id: int
    name: str
    nationality: Optional[str] = None
    bio: Optional[str] = None
    books_count: Optional[int] = None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Author":
        return cls(
            id=data["id"],
            name=data["name"],
            nationality=data.get("nationality"),
            bio=data.get("bio"),
            books_count=data.get("books_count"),
        )


@dataclass
class CategoryRef:
    id: int
    name: str
    slug: str

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "CategoryRef":
        return cls(id=data["id"], name=data["name"], slug=data["slug"])


@dataclass
class Book:
    id: int
    category_id: int
    author_id: int
    title: str
    isbn: str
    copies_total: int
    copies_available: int
    active: bool
    description: Optional[str] = None
    year: Optional[int] = None
    cover_image: Optional[str] = None
    cover_url: Optional[str] = None
    author: Optional[AuthorRef] = None
    category: Optional[CategoryRef] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Book":
        return cls(
            id=data["id"],
            category_id=data["category_id"],
            author_id=data["author_id"],
            title=data["title"],
            isbn=data["isbn"],
            copies_total=data["copies_total"],
            copies_available=data["copies_available"],
            active=bool(data["active"]),
            description=data.get("description"),
            year=data.get("year"),
            cover_image=data.get("cover_image"),
            cover_url=data.get("cover_url"),
            author=AuthorRef.from_json(data["author"]) if data.get("author") else None,
            category=CategoryRef.from_json(data["category"]) if data.get("category") else None,
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )


@dataclass
class Category:
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    books_count: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Category":
        return cls(
            id=data["id"],
            name=data["name"],
            slug=data["slug"],
            description=data.get("description"),
            books_count=data.get("books_count"),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )


@dataclass
class LoanBookRef:
    id: int
    title: str
    isbn: str
    category: Optional[AuthorRef] = None
    author: Optional[AuthorRef] = None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "LoanBookRef":
        return cls(
            id=data["id"],
            title=data["title"],
            isbn=data["isbn"],
            category=AuthorRef.from_json(data["category"]) if data.get("category") else None,
            author=AuthorRef.from_json(data["author"]) if data.get("author") else None,
        )


@dataclass
class LoanUserRef:
    id: int
    name: str
    role: str

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "LoanUserRef":
        return cls(id=data["id"], name=data["name"], role=data["role"])


@dataclass
class Loan:
    id: int
    book_id: int
    user_id: int
    status: str
    loan_date: Optional[str] = None
    due_date: Optional[str] = None
    return_date: Optional[str] = None
    notes: Optional[str] = None
    book: Optional[LoanBookRef] = None
    user: Optional[LoanUserRef] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Loan":
        return cls(
            id=data["id"],
            book_id=data["book_id"],
            user_id=data["user_id"],
            status=data["status"],
            loan_date=data.get("loan_date"),
            due_date=data.get("due_date"),
            return_date=data.get("return_date"),
            notes=data.get("notes"),
            book=LoanBookRef.from_json(data["book"]) if data.get("book") else None,
            user=LoanUserRef.from_json(data["user"]) if data.get("user") else None,
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )


@dataclass
class LoanEvent:
    """Evento del historial de un préstamo (GET /loans/{id}/events)."""

    id: int
    loan_id: int
    type: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    description: Optional[str] = None
    user: Optional[LoanUserRef] = None
    created_at: Optional[str] = None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "LoanEvent":
        return cls(
            id=data["id"],
            loan_id=data["loan_id"],
            type=data["type"],
            from_status=data.get("from_status"),
            to_status=data.get("to_status"),
            description=data.get("description"),
            user=LoanUserRef.from_json(data["user"]) if data.get("user") else None,
            created_at=data.get("created_at"),
        )


@dataclass
class Department:
    id: int
    name: str
    description: Optional[str] = None
    capital: Optional[str] = None
    municipalities: Optional[int] = None
    population: Optional[int] = None
    surface: Optional[float] = None

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Department":
        return cls(
            id=data["id"],
            name=data["name"],
            description=data.get("description"),
            capital=data.get("capital"),
            municipalities=data.get("municipalities"),
            population=data.get("population"),
            surface=data.get("surface"),
        )


@dataclass
class Summary:
    """Respuesta de GET /resumen (clave ``data``)."""

    books: dict[str, int]
    categories: dict[str, int]
    loans: dict[str, int]
    users: dict[str, int]
    authors: dict[str, int] = field(default_factory=dict)
    books_by_category: list[dict[str, Any]] = field(default_factory=list)
    loans_by_month: list[dict[str, Any]] = field(default_factory=list)
    me: dict[str, Any] = field(default_factory=dict)
    recent_loans: list[dict[str, Any]] = field(default_factory=list)
    recent_books: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Summary":
        return cls(
            books=data.get("books", {}),
            categories=data.get("categories", {}),
            loans=data.get("loans", {}),
            users=data.get("users", {}),
            authors=data.get("authors", {}),
            books_by_category=data.get("books_by_category", []),
            loans_by_month=data.get("loans_by_month", []),
            me=data.get("me", {}),
            recent_loans=data.get("recent_loans", []),
            recent_books=data.get("recent_books", []),
        )


T = TypeVar("T")


@dataclass
class PaginatedResult(Generic[T]):
    """Página de resultados de un listado paginado de Laravel (data + meta)."""

    items: list[T]
    current_page: int = 1
    last_page: int = 1
    per_page: int = 15
    total: int = 0
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def has_next(self) -> bool:
        return self.current_page < self.last_page

    @classmethod
    def from_json(cls, payload: dict[str, Any], parse) -> "PaginatedResult":
        meta = payload.get("meta", {})
        items = [parse(item) for item in payload.get("data", [])]
        return cls(
            items=items,
            current_page=meta.get("current_page", 1),
            last_page=meta.get("last_page", 1),
            per_page=meta.get("per_page", len(items)),
            total=meta.get("total", len(items)),
        )
