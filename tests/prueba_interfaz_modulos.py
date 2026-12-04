"""Prueba de interfaz de los módulos contra un backend LibreApp real (no producción).

Abre la app real de Flet y usa las pantallas como un usuario: formularios,
validaciones, errores del servidor junto a cada campo, CRUD, solicitud y
aprobación de préstamos, historial y actualización del dashboard.

    LIBREAPP_TEST_API_URL=http://127.0.0.1:18080/api/v1 \
    LIBREAPP_TEST_ADMIN_EMAIL=... LIBREAPP_TEST_ADMIN_PASSWORD=... \
    LIBREAPP_TEST_READER_EMAIL=... LIBREAPP_TEST_READER_PASSWORD=... \
    python tests/prueba_interfaz_modulos.py
"""

import asyncio
import os
import sys
import traceback
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

API_URL = os.environ["LIBREAPP_TEST_API_URL"]
if "libreapp.website" in API_URL:
    raise SystemExit("Esta prueba crea registros: no se ejecuta contra producción.")
os.environ["LIBREAPP_API_URL"] = API_URL

import config  # noqa: E402

config.STORAGE_TOKEN_KEY = "libreapp.token.pruebas"

import flet as ft  # noqa: E402

import main as app_main  # noqa: E402
import validators  # noqa: E402

TAG = f"PRUEBA-UI-{uuid.uuid4().hex[:5]}"
ISBN = f"978-{uuid.uuid4().int % 10**10:010d}"  # ISBN válido: dígitos y guiones
results: list[tuple[bool, str]] = []


def check(label, ok):
    results.append((bool(ok), label))


def walk(control):
    """Recorre el árbol de controles."""
    yield control
    for attr in ("controls", "content", "actions"):
        child = getattr(control, attr, None)
        if isinstance(child, list):
            for c in child:
                yield from walk(c)
        elif isinstance(child, ft.Control):
            yield from walk(child)


def field(dialog, label):
    return next(c for c in walk(dialog) if isinstance(c, (ft.TextField, ft.Dropdown)) and c.label == label)


def top_dialog(page):
    return page._dialogs.controls[-1]


async def click(button):
    result = button.on_click(None)
    if asyncio.iscoroutine(result):
        await result
    await asyncio.sleep(0.8)


async def login(app, role):
    token, user = await app.services.auth.login(os.environ[f"LIBREAPP_TEST_{role}_EMAIL"], os.environ[f"LIBREAPP_TEST_{role}_PASSWORD"])
    await app.on_login(token, user)
    await asyncio.sleep(1)


async def open_section(app, label):
    app.navigate_to(label)
    await asyncio.sleep(2.5)
    return app.content_holder.content


async def run(page: ft.Page):
    app = app_main.LibreApp(page)
    try:
        await app.session.clear()
        await app.start()

        # ---------------------------------------------------- administrador
        await login(app, "ADMIN")
        categories = await open_section(app, "Categorías")
        dialog = categories._form()
        field(dialog, "Nombre").value = ""
        await click(dialog.actions[-1])
        check("validación local: el nombre vacío se marca junto al campo", field(dialog, "Nombre").error == "El nombre es obligatorio.")
        field(dialog, "Nombre").value = f"{TAG} Categoría"
        field(dialog, "Nombre").on_change(None)
        check("el slug se genera a partir del nombre, como en la web", field(dialog, "Slug").value == validators.slugify(f"{TAG} Categoría") and field(dialog, "Slug").read_only)
        await click(dialog.actions[-1])
        await asyncio.sleep(1.5)
        names = [c.name for c in categories._table.result.items] if categories._table.result else []
        created = any(n == f"{TAG} Categoría" for n in names) or (await app.services.categories.list(search=TAG)).total == 1
        check("crear categoría desde el formulario y verla en la tabla", created)

        category = (await app.services.categories.list(search=TAG)).items[0]
        dialog = categories._form()
        field(dialog, "Nombre").value = category.name
        field(dialog, "Nombre").on_change(None)
        await click(dialog.actions[-1])
        check("422 del servidor: nombre repetido mostrado junto al campo", field(dialog, "Nombre").error == "Ya existe una categoría con ese nombre.")
        dialog.open = False
        page.update()

        authors = await open_section(app, "Autores")
        dialog = authors._form()
        field(dialog, "Nombre").value = f"{TAG} Autora"
        await click(dialog.actions[-1])
        await asyncio.sleep(1.5)
        author = (await app.services.authors.list(search=TAG)).items[0]
        check("crear autor desde el formulario", author.name == f"{TAG} Autora")

        books = await open_section(app, "Libros")
        dialog = await books._create()
        await asyncio.sleep(0.5)
        field(dialog, "Título").value = f"{TAG} Libro"
        field(dialog, "ISBN").value = ISBN
        field(dialog, "Autor").value = str(author.id)
        field(dialog, "Categoría").value = str(category.id)
        field(dialog, "Año de publicación").value = "2025"
        field(dialog, "Ejemplares totales").value = "2"
        field(dialog, "Ejemplares disponibles").value = "3"
        await click(dialog.actions[-1])
        check("validación local: disponibles no pueden superar el total", field(dialog, "Ejemplares disponibles").error is not None)
        field(dialog, "Ejemplares disponibles").value = "2"
        await click(dialog.actions[-1])
        await asyncio.sleep(1.5)
        listed = (await app.services.books.list(search=TAG)).items
        if not listed:
            visible = [(getattr(c, "label", None), getattr(c, "error", None) or getattr(c, "error_text", None)) for c in walk(dialog) if isinstance(c, (ft.TextField, ft.Dropdown))]
            messages = [c.value for c in walk(dialog) if isinstance(c, ft.Text) and c.visible and c.value]
            results.append((False, f"detalle del formulario: errores={[v for v in visible if v[1]]} mensajes={messages[-3:]}"))
        check("crear libro con autor y categoría desde el formulario", len(listed) == 1 and listed[0].author.id == author.id)
        book = listed[0]

        categories = await open_section(app, "Categorías")
        await asyncio.sleep(1)
        categories._confirm_delete(category)
        await asyncio.sleep(0.5)
        await click(top_dialog(page).actions[-1])
        check("409 al eliminar una categoría con libros: la categoría sigue existiendo", (await app.services.categories.list(search=TAG)).total == 1)

        dashboard = await open_section(app, "Dashboard")
        before = (await app.services.dashboard.summary()).loans.get("active", 0)
        await app.logout()

        # ------------------------------------------------------------ lector
        await login(app, "READER")
        check("el lector no ve «Autores» en el menú", "Autores" not in app.nav_labels())
        catalog = await open_section(app, "Catálogo")
        catalog._search.search_input.value = TAG
        await catalog._apply_filters()
        await asyncio.sleep(1)
        check("el catálogo encuentra el libro creado en la app de administración", len(catalog._grid.controls) == 1)
        await catalog._show_detail(book)
        await asyncio.sleep(1)
        detail = top_dialog(page)
        notes = next(c for c in walk(detail) if isinstance(c, ft.TextField) and c.label and c.label.startswith("Notas"))
        notes.value = f"{TAG} solicitud desde el móvil"
        request_button = next(a for a in detail.actions if isinstance(a, ft.FilledButton))
        await click(request_button)
        await asyncio.sleep(1)
        loans = await open_section(app, "Mis préstamos")
        await asyncio.sleep(1)
        mine = loans._table.result.items if loans._table.result else []
        check("la solicitud aparece en «Mis préstamos» como pendiente", any(l.book_id == book.id and l.status == "pending" for l in mine))
        loan = next(l for l in mine if l.book_id == book.id)
        await app.logout()

        # --------------------------------------------- administrador: préstamos
        await login(app, "ADMIN")
        loans = await open_section(app, "Préstamos")
        loans._search.search_input.value = TAG
        await loans._apply()
        await asyncio.sleep(1)
        check("búsqueda de préstamos en el servidor desde la pantalla", [l.id for l in loans._table.result.items] == [loan.id])
        confirm = loans._process(loan, "approve")
        await click(confirm.actions[-1])
        await asyncio.sleep(1.5)
        status = loans._table.result.items[0].status if loans._table.result.items else None
        check("aprobar desde la pantalla actualiza la tabla a «active»", status == "active")
        await loans._history(loan)
        await asyncio.sleep(1)
        history_texts = [c.value for c in walk(top_dialog(page)) if isinstance(c, ft.Text)]
        check("el historial muestra creación y aprobación", "Solicitud creada" in history_texts and "Aprobado" in history_texts)
        top_dialog(page).open = False
        page.update()

        dashboard = await open_section(app, "Dashboard")
        await asyncio.sleep(1)
        after = (await app.services.dashboard.summary()).loans.get("active", 0)
        stat_texts = [c.value for c in walk(dashboard) if isinstance(c, ft.Text)]
        check("el dashboard refleja el préstamo aprobado", after == before + 1 and str(after) in stat_texts)

        confirm = loans._process(loan, "return")
        await click(confirm.actions[-1])
        check("registrar devolución", (await app.services.loans.get(loan.id)).status == "returned")
        await app.logout()
    except Exception:
        results.append((False, "error inesperado:\n" + traceback.format_exc()))
    finally:
        await app.session.clear()
        await page.window.close()


if __name__ == "__main__":
    ft.run(run, assets_dir=str(ROOT / "assets"))
    for ok, label in results:
        print(f"{'OK   ' if ok else 'FALLA'} {label}")
    passed = sum(ok for ok, _ in results)
    print(f"\n{passed}/{len(results)} comprobaciones correctas")
    sys.exit(0 if results and passed == len(results) else 1)
