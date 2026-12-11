"""Pruebas unitarias: no requieren red ni backend."""

from datetime import date

import httpx
import pytest

import validators
from models import Book, Loan, LoanEvent, PaginatedResult, Summary
from services.api_client import (
    ApiClient,
    ConflictError,
    ConnectionFailedError,
    ForbiddenError,
    NotFoundError,
    ServerError,
    ServiceUnavailableError,
    TooManyRequestsError,
    UnauthorizedError,
    ValidationError,
)
from services.books_service import BooksService
from services.loans_service import LoansService
from services.messages import translate, translate_errors
from ui.formatting import days_until, due_label, format_date, format_month, format_number, parse_date


# --------------------------------------------------------------- traducciones

@pytest.mark.parametrize(
    "original, esperado",
    [
        ("The title field is required.", "El campo título es obligatorio."),
        ("The isbn has already been taken.", "El valor de ISBN ya está registrado."),
        ("The selected category id is invalid.", "El valor seleccionado de categoría no es válido."),
        ("The year field must be at least 1000.", "El campo año debe ser al menos 1000."),
        ("This book cannot be deleted because it has associated loans.", "No se puede eliminar este libro porque tiene préstamos asociados."),
        ("You already have three active loans.", "Ya tienes 3 préstamos activos. Debes devolver uno antes de solicitar otro."),
        ("Mensaje desconocido", "Mensaje desconocido"),
    ],
)
def test_traduce_mensajes_de_la_api(original, esperado):
    assert translate(original) == esperado


def test_traduce_errores_por_campo():
    assert translate_errors({"name": ["The name field is required."]}) == {"name": ["El campo nombre es obligatorio."]}


# --------------------------------------------------------------------- fechas

def test_fechas_iso_y_relativas():
    assert parse_date("2026-12-04T00:00:00.000000Z") == date(2026, 12, 4)
    assert format_date("2026-01-09") == "09/01/2026"
    assert format_date(None) == "—"
    assert format_month("2026-12") == "dic 2026"
    hoy = date(2026, 12, 4)
    assert days_until("2026-12-07", hoy) == 3
    assert due_label("2026-12-04", hoy) == "vence hoy"
    assert due_label("2026-12-02", hoy) == "vencido hace 2 días"
    assert format_number(1234567) == "1.234.567"


# ---------------------------------------------------------------- validaciones

def test_validacion_de_libros():
    errores = validators.validate_book({"title": "", "isbn": "", "copies_total": "0", "copies_available": "1", "year": "20"})
    assert set(errores) == {"title", "isbn", "author_id", "category_id", "year", "copies_total", "copies_available"}
    valido = {"title": "Rayuela", "isbn": "978-84-376-0494-7", "author_id": 1, "category_id": 1, "year": "1963", "copies_total": "2", "copies_available": "2"}
    assert validators.validate_book(valido) == {}
    assert "copies_available" in validators.validate_book({**valido, "copies_available": "3"})
    assert validators.validate_book({**valido, "isbn": "PRUEBA-ABC-1"}) == {}  # el backend acepta cualquier texto
    assert "isbn" in validators.validate_book({**valido, "isbn": "9" * 192})


def test_validacion_de_categorias_autores_y_notas():
    assert validators.validate_category({"name": "Ciencia", "slug": "Ciencia Ficción"}) == {"slug": "El slug solo admite minúsculas, números y guiones."}
    assert validators.slugify("Ciencia Ficción y Fantasía") == "ciencia-ficcion-y-fantasia"
    assert "name" in validators.validate_author({"name": " "})
    assert validators.validate_loan_notes("x" * 1001) is not None


# --------------------------------------------------------------------- modelos

def test_modelos_del_contrato_ampliado():
    book = Book.from_json({
        "id": 1, "category_id": 2, "author_id": 3, "title": "T", "isbn": "1", "copies_total": 2, "copies_available": 1,
        "active": 1, "cover_url": "https://x/y.jpg", "author": {"id": 3, "name": "A"}, "category": {"id": 2, "name": "C", "slug": "c"},
    })
    assert book.active is True and book.cover_url == "https://x/y.jpg" and book.author.name == "A"
    loan = Loan.from_json({"id": 5, "book_id": 1, "user_id": 9, "status": "active",
                           "book": {"id": 1, "title": "T", "isbn": "1", "category": {"id": 2, "name": "C"}, "author": None}})
    assert loan.book.category.name == "C" and loan.book.author is None
    event = LoanEvent.from_json({"id": 1, "loan_id": 5, "type": "overdue", "user": None})
    assert event.user is None
    summary = Summary.from_json({"books": {}, "categories": {}, "loans": {}, "users": {}, "me": {"loans": {"active": 1}}, "loans_by_month": [{"month": "2026-12", "total": 1}]})
    assert summary.me["loans"]["active"] == 1 and summary.loans_by_month[0]["total"] == 1
    page = PaginatedResult.from_json({"data": [], "meta": {"current_page": 1, "last_page": 2, "per_page": 15, "total": 20}}, Book.from_json)
    assert page.has_next


# ------------------------------------------------------- cliente HTTP (simulado)

def _client(status: int, body: dict, headers: dict | None = None, captured: list | None = None) -> ApiClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if captured is not None:
            captured.append(request)
        return httpx.Response(status, json=body, headers=headers or {})

    return ApiClient(base_url="http://api/api/v1", transport=httpx.MockTransport(handler))


@pytest.mark.parametrize(
    "status, tipo",
    [(401, UnauthorizedError), (403, ForbiddenError), (404, NotFoundError), (409, ConflictError), (422, ValidationError), (429, TooManyRequestsError), (500, ServerError)],
)
async def test_errores_http(status, tipo):
    client = _client(status, {"message": "x"})
    with pytest.raises(tipo):
        await client.get("/books")


async def test_409_y_422_llegan_traducidos():
    with pytest.raises(ConflictError) as conflicto:
        await _client(409, {"message": "This category cannot be deleted because it has associated books."}).delete("/categories/1")
    assert conflicto.value.message == "No se puede eliminar esta categoría porque tiene libros asociados."
    with pytest.raises(ValidationError) as validacion:
        await _client(422, {"message": "x", "errors": {"isbn": ["The isbn has already been taken."]}}).post("/books")
    assert validacion.value.field_error("isbn") == "El valor de ISBN ya está registrado."


async def test_sin_conexion():
    def handler(request):
        raise httpx.ConnectError("sin red", request=request)

    with pytest.raises(ConnectionFailedError):
        await ApiClient(base_url="http://api/api/v1", transport=httpx.MockTransport(handler)).get("/books")


async def test_filtros_de_prestamos_y_portada_multipart():
    captured: list[httpx.Request] = []
    empty = {"data": [], "meta": {"current_page": 1, "last_page": 1, "per_page": 15, "total": 0}}
    client = _client(200, empty, captured=captured)
    await LoansService(client).list(search="ana", status="active", category_id=3, date_field="due_date", date_from=date(2026, 1, 1), date_to=date(2026, 1, 31), sort="due_date", direction="asc")
    params = dict(captured[-1].url.params)
    assert params == {"search": "ana", "status": "active", "category_id": "3", "date_field": "due_date",
                      "date_from": "2026-01-01", "date_to": "2026-01-31", "sort": "due_date", "direction": "asc", "page": "1"}

    book_json = {"data": {"id": 1, "category_id": 1, "author_id": 1, "title": "T", "isbn": "1", "copies_total": 1, "copies_available": 1, "active": True}}
    client = _client(200, book_json, captured=captured)
    await BooksService(client).update(1, {"title": "T", "active": False}, cover=("p.png", b"\x89PNG", "image/png"))
    request = captured[-1]
    assert request.method == "POST" and request.url.path.endswith("/books/1")
    assert b'name="_method"' in request.content and b"PATCH" in request.content and b'name="active"\r\n\r\n0' in request.content
    assert request.extensions["timeout"]["read"] == 60.0  # la portada tiene más margen
    assert captured[0].extensions["timeout"]["read"] == 15.0  # las peticiones JSON usan el tiempo normal



async def test_error_conexion_reporta_monitoreo():
    captured = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/mobile-errors"):
            captured.append(request)
            return httpx.Response(202, json={"message": "Event received."})

        raise httpx.ConnectError("sin red", request=request)

    client = ApiClient(
        base_url="http://api/api/v1",
        transport=httpx.MockTransport(handler),
    )
    client.set_token("token-de-prueba")

    with pytest.raises(ConnectionFailedError):
        await client.get("/books")

    assert len(captured) == 1
    report = captured[0]
    assert report.url.path == "/api/v1/mobile-errors"
    assert report.headers["Authorization"] == "Bearer token-de-prueba"
    assert report.content == b'{"event_type":"network_error","method":"GET"}'

    await client.close()


async def test_timeout_reporta_monitoreo():
    captured = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/mobile-errors"):
            captured.append(request)
            return httpx.Response(202, json={"message": "Event received."})

        raise httpx.ReadTimeout("tiempo agotado", request=request)

    client = ApiClient(
        base_url="http://api/api/v1",
        transport=httpx.MockTransport(handler),
    )
    client.set_token("token-de-prueba")

    with pytest.raises(Exception) as error:
        await client.get("/books")

    assert type(error.value).__name__ == "RequestTimeoutError"
    assert len(captured) == 1
    report = captured[0]
    assert report.url.path == "/api/v1/mobile-errors"
    assert report.headers["Authorization"] == "Bearer token-de-prueba"
    assert report.content == b'{"event_type":"timeout","method":"GET"}'

    await client.close()


async def test_error_500_reporta_monitoreo_sin_exponer_datos():
    captured = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/mobile-errors"):
            captured.append(request)
            return httpx.Response(202, json={"message": "Event received."})

        return httpx.Response(
            503,
            json={"message": "Error interno", "password": "dato-privado"},
        )

    client = ApiClient(
        base_url="http://api/api/v1",
        transport=httpx.MockTransport(handler),
    )
    client.set_token("token-de-prueba")

    with pytest.raises(ServiceUnavailableError):
        await client.get("/books")

    assert len(captured) == 1

    report = captured[0]

    assert report.method == "POST"
    assert report.url.path == "/api/v1/mobile-errors"
    assert report.headers["Authorization"] == "Bearer token-de-prueba"
    assert report.read() == b'{"event_type":"http_error","method":"GET","status":503}'
    assert b"password" not in report.content
    assert b"token-de-prueba" not in report.content

    await client.close()


async def test_error_500_sin_sesion_no_envia_reporte():
    captured = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(500, json={"message": "Error"})

    client = ApiClient(
        base_url="http://api/api/v1",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(ServerError):
        await client.get("/books")

    assert len(captured) == 1
    assert captured[0].url.path == "/api/v1/books"

    await client.close()
def test_numero_de_fila_continua_entre_paginas():
    from ui.widgets import DataTableView

    tabla = DataTableView(columns_spec=[], fetch=None, row_cells=None)
    # El id interno puede saltar (TiDB asigna por bloques); la tabla muestra la posición.
    a, b = Loan(id=1, book_id=1, user_id=1, status="active"), Loan(id=2030001, book_id=1, user_id=1, status="active")
    tabla.result = PaginatedResult(items=[a, b], current_page=2, last_page=2, per_page=15, total=17)
    assert [tabla.row_number(a), tabla.row_number(b)] == [16, 17]
