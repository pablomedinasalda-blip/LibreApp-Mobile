"""Pruebas de integración de los servicios contra un backend LibreApp real.

Se ejecutan solo si se define LIBREAPP_TEST_API_URL (por ejemplo, la copia
local del backend en Docker). NUNCA apuntar a producción: crean y eliminan
registros de prueba con el prefijo «PRUEBA».

    LIBREAPP_TEST_API_URL=http://127.0.0.1:18080/api/v1 \
    LIBREAPP_TEST_ADMIN_EMAIL=... LIBREAPP_TEST_ADMIN_PASSWORD=... \
    LIBREAPP_TEST_READER_EMAIL=... LIBREAPP_TEST_READER_PASSWORD=... \
    python -m pytest -m integration
"""

import os
import uuid
from datetime import date, timedelta

import pytest
import pytest_asyncio

from services import Services
from services.api_client import ApiClient, ConflictError, ForbiddenError, NotFoundError, UnauthorizedError, ValidationError

API_URL = os.getenv("LIBREAPP_TEST_API_URL")
pytestmark = [
    pytest.mark.integration,
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.skipif(not API_URL, reason="LIBREAPP_TEST_API_URL no definida"),
]
if API_URL and "libreapp.website" in API_URL:
    raise RuntimeError("Las pruebas de integración escriben datos: no se ejecutan contra producción.")

TAG = f"PRUEBA-{uuid.uuid4().hex[:6]}"


async def _session(role: str) -> Services:
    services = Services(ApiClient(base_url=API_URL, timeout=30))
    await services.auth.login(os.environ[f"LIBREAPP_TEST_{role}_EMAIL"], os.environ[f"LIBREAPP_TEST_{role}_PASSWORD"])
    return services


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def admin():
    services = await _session("ADMIN")
    yield services
    await services.auth.logout()
    await services.client.close()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def reader():
    services = await _session("READER")
    yield services
    await services.auth.logout()
    await services.client.close()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def catalog(admin):
    """Autor, categoría y libro de prueba (con 2 ejemplares)."""
    author = await admin.authors.create({"name": f"{TAG} Autora", "nationality": "Colombiana"})
    category = await admin.categories.create({"name": f"{TAG} Categoría", "slug": f"{TAG.lower()}-categoria"})
    book = await admin.books.create({
        "title": f"{TAG} Libro", "isbn": f"{TAG}-0001", "author_id": author.id, "category_id": category.id,
        "year": 2024, "copies_total": 2, "copies_available": 2, "active": True,
    })
    return {"author": author, "category": category, "book": book}


# ------------------------------------------------------------------ permisos

async def test_permisos_por_rol(admin, reader, catalog):
    me = await reader.auth.me()
    assert me.role == "reader"
    with pytest.raises(ForbiddenError):
        await reader.categories.create({"name": "No", "slug": "no-permitido"})
    with pytest.raises(ForbiddenError):
        await reader.authors.create({"name": "No"})
    with pytest.raises(ForbiddenError):
        await reader.users.list()
    with pytest.raises(NotFoundError):
        await reader.books.get(999999999)
    users = await admin.users.list(search=me.email)
    assert users.items[0].id == me.id


async def test_sin_token_401():
    anonymous = Services(ApiClient(base_url=API_URL))
    with pytest.raises(UnauthorizedError):
        await anonymous.books.list()
    await anonymous.client.close()


# ------------------------------------------------------- autores y categorías

async def test_crud_de_autores(admin, catalog):
    author = await admin.authors.create({"name": f"{TAG} Temporal"})
    updated = await admin.authors.update(author.id, {"bio": "Biografía de prueba"})
    assert updated.bio == "Biografía de prueba"
    found = await admin.authors.list(search=f"{TAG} Temporal")
    assert found.total == 1
    with pytest.raises(ConflictError) as conflict:
        await admin.authors.delete(catalog["author"].id)  # tiene un libro
    assert "libros asociados" in conflict.value.message
    await admin.authors.delete(author.id)
    with pytest.raises(NotFoundError):
        await admin.authors.get(author.id)


async def test_crud_de_categorias(admin, catalog):
    with pytest.raises(ValidationError) as invalid:
        await admin.categories.create({"name": "", "slug": catalog["category"].slug})
    assert invalid.value.field_error("name") == "El campo nombre es obligatorio."
    assert invalid.value.field_error("slug") == "El valor de slug ya está registrado."
    category = await admin.categories.create({"name": f"{TAG} Vacía", "slug": f"{TAG.lower()}-vacia"})
    assert (await admin.categories.update(category.id, {"description": "Sin libros"})).description == "Sin libros"
    listed = await admin.categories.list(search=TAG)
    counts = {c.name: c.books_count for c in listed.items}
    assert counts[f"{TAG} Categoría"] == 1 and counts[f"{TAG} Vacía"] == 0
    with pytest.raises(ConflictError):
        await admin.categories.delete(catalog["category"].id)
    await admin.categories.delete(category.id)


# -------------------------------------------------------------------- libros

async def test_libros_crud_filtros_y_permisos(admin, reader, catalog):
    book = catalog["book"]
    with pytest.raises(ValidationError) as duplicated:
        await admin.books.create({**{"title": "Copia", "isbn": book.isbn, "author_id": book.author_id, "category_id": book.category_id, "copies_total": 1, "copies_available": 1}})
    assert duplicated.value.field_error("isbn") == "El valor de ISBN ya está registrado."
    with pytest.raises(ValidationError):
        await admin.books.update(book.id, {"copies_available": 5})  # supera el total
    with pytest.raises(ForbiddenError):
        await reader.books.update(book.id, {"title": "No"})

    hidden = await admin.books.create({"title": f"{TAG} Inactivo", "isbn": f"{TAG}-0002", "author_id": book.author_id, "category_id": book.category_id, "copies_total": 1, "copies_available": 1, "active": False})
    assert (await admin.books.list(search=TAG, active=False)).total == 1
    assert {b.id for b in (await reader.books.list(search=TAG)).items} == {book.id}  # el lector no ve inactivos
    assert (await admin.books.list(category_id=book.category_id)).total == 2
    titles = [b.title for b in (await admin.books.list(search=TAG, sort="title", direction="asc")).items]
    assert titles == sorted(titles)
    first_page = await admin.books.list(search=TAG, per_page=1)
    assert first_page.total == 2 and first_page.last_page == 2 and first_page.has_next
    await admin.books.delete(hidden.id)


# ----------------------------------------------------------------- préstamos

async def test_ciclo_de_prestamo_historial_y_resumen(admin, reader, catalog):
    book = catalog["book"]
    me = await reader.auth.me()
    before = await admin.dashboard.summary()

    loan = await reader.loans.create(book.id, f"{TAG} nota inicial")
    assert loan.status == "pending" and loan.book.category.id == book.category_id
    loan = await reader.loans.update_notes(loan.id, f"{TAG} nota editada")

    # Filtros del servidor (administrador)
    assert (await admin.loans.list(search=f"{TAG} nota editada")).total == 1
    assert (await admin.loans.list(status="pending", user_id=me.id, category_id=book.category_id)).total >= 1
    today = date.today()
    assert (await admin.loans.list(search=TAG, date_field="created_at", date_from=today, date_to=today)).total == 1
    assert (await admin.loans.list(search=TAG, date_field="created_at", date_from=today + timedelta(days=1))).total == 0

    approved = await admin.loans.approve(loan.id)
    assert approved.status == "active"
    assert (await admin.books.get(book.id)).copies_available == 1
    with pytest.raises(ConflictError):
        await reader.loans.update_notes(loan.id, "ya no es pendiente")
    with pytest.raises(ConflictError):
        await reader.loans.delete(loan.id)

    after = await admin.dashboard.summary()
    assert after.loans["active"] == before.loans["active"] + 1  # el dashboard se actualiza
    mine = await reader.dashboard.summary()
    assert any(u["id"] == loan.id for u in mine.me["upcoming_returns"])

    returned = await admin.loans.return_book(loan.id)
    assert returned.status == "returned" and (await admin.books.get(book.id)).copies_available == 2

    events = await reader.loans.events(loan.id)
    assert [e.type for e in events] == ["created", "updated", "approved", "returned"]
    assert events[2].user is not None and events[2].to_status == "active"


async def test_rechazo_eliminacion_y_privacidad(admin, reader, catalog):
    loan = await reader.loans.create(catalog["book"].id)
    rejected = await admin.loans.reject(loan.id)
    assert rejected.status == "rejected"
    assert [e.type for e in await admin.loans.events(loan.id)] == ["created", "rejected"]
    await reader.loans.delete(loan.id)
    with pytest.raises(NotFoundError):
        await reader.loans.get(loan.id)

    own = await reader.loans.list(per_page=100)
    me = await reader.auth.me()
    assert all(l.user_id == me.id for l in own.items)


async def test_limite_de_tres_prestamos(admin, reader, catalog):
    book = await admin.books.create({"title": f"{TAG} Límite", "isbn": f"{TAG}-0003", "author_id": catalog["author"].id, "category_id": catalog["category"].id, "copies_total": 5, "copies_available": 5})
    current = (await reader.dashboard.summary()).me["loans"]
    in_use = current["active"] + current["overdue"]
    approved = []
    for _ in range(3 - in_use):
        loan = await reader.loans.create(book.id)
        approved.append(await admin.loans.approve(loan.id))
    with pytest.raises(ValidationError) as limit:
        await reader.loans.create(book.id)
    assert limit.value.field_error("loan").startswith("Ya tienes 3 préstamos activos")
    for loan in approved:
        await admin.loans.return_book(loan.id)


async def test_departamentos_por_endpoint_propio(reader):
    departments = await reader.departments.list()
    assert len(departments) > 0 and all(d.name for d in departments)
