"""Formulario de libro (crear/editar), solo administrador.

Autores y categorías se cargan desde la API (GET /authors, GET /categories).
La portada se elige con FilePicker y se envía en multipart; la API valida
formato (jpg, jpeg, png, webp) y tamaño (máx. 2 MB).
"""

from typing import Awaitable, Callable, Optional

import flet as ft

import validators
from models import Book
from services import Services
from services.api_client import ApiError
from ui.components import muted_text, secondary_button, show_message, text_field
from ui.theme import Palette, Size, Space
from ui.widgets import dropdown_value, form_dialog, select_field

MAX_COVER_BYTES = 2 * 1024 * 1024
COVER_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


async def open_book_form(
    page: ft.Page,
    services: Services,
    book: Optional[Book] = None,
    on_saved: Optional[Callable[[], Awaitable[None]]] = None,
) -> Optional[ft.AlertDialog]:
    try:
        authors, categories = await services.authors.list_all(), await services.categories.list_all()
    except ApiError as error:
        show_message(page, error.message, "error")
        return
    if not authors or not categories:
        show_message(page, "Primero registra al menos un autor y una categoría.", "warning")
        return

    f = {
        "title": text_field(label="Título", value=book.title if book else "", max_length=191),
        "isbn": text_field(label="ISBN", value=book.isbn if book else "", max_length=191),
        "author_id": select_field("Autor", [(a.id, a.name) for a in authors], book.author_id if book else None),
        "category_id": select_field("Categoría", [(c.id, c.name) for c in categories], book.category_id if book else None),
        "year": text_field(label="Año de publicación", value=str(book.year) if book and book.year else "", keyboard_type=ft.KeyboardType.NUMBER, input_filter=ft.NumbersOnlyInputFilter()),
        "copies_total": text_field(label="Ejemplares totales", value=str(book.copies_total) if book else "1", keyboard_type=ft.KeyboardType.NUMBER, input_filter=ft.NumbersOnlyInputFilter()),
        "copies_available": text_field(label="Ejemplares disponibles", value=str(book.copies_available) if book else "1", keyboard_type=ft.KeyboardType.NUMBER, input_filter=ft.NumbersOnlyInputFilter()),
        "description": text_field(label="Descripción", value=book.description or "" if book else "", multiline=True, min_lines=3, max_lines=6),
        "cover_image": ft.Text(visible=False),  # destino de los errores 422 de la portada
    }
    active = ft.Switch(label="Libro activo (visible en el catálogo)", value=book.active if book else True, active_color=Palette.NAVY)
    cover: dict = {"file": None}
    cover_label = muted_text("Sin portada nueva" if book else "Sin portada", size=Size.SMALL)
    cover_error = ft.Text(visible=False, color="#dc4545", size=Size.SMALL)
    picker = ft.FilePicker()

    async def choose_cover(e):
        files = await picker.pick_files(
            dialog_title="Elegir portada", allowed_extensions=list(COVER_TYPES), with_data=True, file_type=ft.FilePickerFileType.CUSTOM
        )
        if not files:
            return
        chosen = files[0]
        extension = chosen.name.rsplit(".", 1)[-1].lower()
        data = chosen.bytes or (open(chosen.path, "rb").read() if chosen.path else None)
        cover_error.visible = False
        if extension not in COVER_TYPES or not data:
            cover_error.value, cover_error.visible = "La portada debe ser JPG, PNG o WEBP.", True
        elif len(data) > MAX_COVER_BYTES:
            cover_error.value, cover_error.visible = "La portada no puede superar 2 MB.", True
        else:
            cover["file"] = (chosen.name, data, COVER_TYPES[extension])
            cover_label.value = f"Portada seleccionada: {chosen.name} ({len(data) // 1024} KB)"
        page.update()

    def values() -> dict:
        return {
            "title": (f["title"].value or "").strip(),
            "isbn": (f["isbn"].value or "").strip(),
            "author_id": dropdown_value(f["author_id"]),
            "category_id": dropdown_value(f["category_id"]),
            "year": (f["year"].value or "").strip() or None,
            "copies_total": (f["copies_total"].value or "").strip(),
            "copies_available": (f["copies_available"].value or "").strip(),
        }

    async def save():
        data = values()
        payload = {
            **data,
            "year": int(data["year"]) if data["year"] else None,
            "copies_total": int(data["copies_total"]),
            "copies_available": int(data["copies_available"]),
            "description": (f["description"].value or "").strip() or None,
            "active": bool(active.value),
        }
        if book:
            await services.books.update(book.id, payload, cover=cover["file"])
            message = "Libro actualizado correctamente."
        else:
            await services.books.create(payload, cover=cover["file"])
            message = "Libro registrado correctamente."
        if on_saved:
            await on_saved()
        return message

    def two(a, b):
        return ft.ResponsiveRow([ft.Container(a, col={"xs": 12, "sm": 6}), ft.Container(b, col={"xs": 12, "sm": 6})], spacing=Space.M, run_spacing=Space.M)

    return form_dialog(
        page,
        "Editar libro" if book else "Registrar nuevo libro",
        fields=f,
        controls=[
            f["title"],
            two(f["isbn"], f["year"]),
            two(f["author_id"], f["category_id"]),
            two(f["copies_total"], f["copies_available"]),
            f["description"],
            active,
            ft.Row([secondary_button("Elegir portada", icon=ft.Icons.IMAGE_OUTLINED, on_click=choose_cover), cover_label], wrap=True),
            cover_error,
            f["cover_image"],
        ],
        on_save=save,
        validate=lambda: validators.validate_book(values()),
        save_text="Guardar cambios" if book else "Registrar libro",
    )
