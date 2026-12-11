
"""Pantalla: Autores (administrador). CRUD sobre /authors con caché offline."""

from dataclasses import asdict
from math import ceil

import flet as ft

import validators
from models import Author, PaginatedResult
from services.api_client import (
    ApiError,
    ConnectionFailedError,
    RequestTimeoutError,
)
from ui import theme
from ui.components import card, confirm_dialog, primary_button, text_field
from ui.screens.base import Screen
from ui.theme import Palette, Size
from ui.widgets import (
    Column,
    DataTableView,
    SearchField,
    search_text,
    form_dialog,
    icon_action,
    section_header,
)


LOCAL_PAGE_SIZE = 15
CACHE_RESOURCE = "authors"


@ft.control
class AuthorsScreen(Screen):
    def init(self):
        self.title = "Gestión de autores"
        self.subtitle = "Autores de los libros de la biblioteca."
        super().init()

    def build_content(self):
        self._search = SearchField(
            hint="Buscar por nombre o nacionalidad...",
            on_search=lambda q: self._table.reload(reset_page=True),
        )

        self._table = DataTableView(
            columns_spec=[
                Column("Nombre"),
                Column("Nacionalidad"),
                Column("Libros", numeric=True),
                Column("Acciones"),
            ],
            fetch=self._fetch_authors,
            row_cells=self._row,
            empty_message="No hay autores que coincidan con la búsqueda.",
        )

        return [
            card(self._search, mobile=self.mobile),
            section_header(
                "Autores registrados",
                actions=[
                    primary_button(
                        "Nuevo autor",
                        icon=ft.Icons.ADD,
                        on_click=lambda e: self._form(),
                    )
                ],
            ),
            self._table,
        ]

    async def load(self):
        """Descarga el catálogo completo para disponer de él sin conexión."""
        try:
            authors = await self.services.authors.list_all()
            self._save_cache(authors)
        except (ConnectionFailedError, RequestTimeoutError):
            # La tabla utilizará la caché si la API no está disponible.
            pass
        except ApiError:
            # No ocultar errores de autenticación o permisos.
            pass

    def _save_cache(self, authors: list[Author]):
        if not self.local_db or not self.user:
            return

        self.local_db.clear_resource(self.user.id, CACHE_RESOURCE)
        self.local_db.save_records(
            self.user.id,
            CACHE_RESOURCE,
            [asdict(author) for author in authors],
        )

    def _cached_authors(self) -> list[Author]:
        if not self.local_db or not self.user:
            return []

        records = self.local_db.get_records(self.user.id, CACHE_RESOURCE)
        return [Author.from_json(record) for record in records]

    async def _fetch_authors(self, page, sort, direction):
        search = search_text(self._search) or None

        try:
            return await self.services.authors.list(
                page=page,
                search=search,
            )
        except (ConnectionFailedError, RequestTimeoutError):
            authors = self._cached_authors()

            if not authors:
                raise

            return self._paginate_local(authors, page, search, sort, direction)

    @staticmethod
    def _paginate_local(authors, page, search, sort, direction):
        """Filtra y pagina los autores almacenados en SQLite."""
        if search:
            term = search.casefold()
            authors = [
                author
                for author in authors
                if term in author.name.casefold()
                or term in (author.nationality or "").casefold()
            ]

        if sort:
            reverse = direction == "desc"
            authors = sorted(
                authors,
                key=lambda author: str(getattr(author, sort, "") or "").casefold(),
                reverse=reverse,
            )
        else:
            authors = sorted(authors, key=lambda author: author.name.casefold())

        total = len(authors)
        last_page = max(1, ceil(total / LOCAL_PAGE_SIZE))
        current_page = min(max(1, page), last_page)
        start = (current_page - 1) * LOCAL_PAGE_SIZE

        return PaginatedResult(
            items=authors[start:start + LOCAL_PAGE_SIZE],
            current_page=current_page,
            last_page=last_page,
            per_page=LOCAL_PAGE_SIZE,
            total=total,
        )

    async def _refresh_cache(self):
        """Actualiza la caché después de un CRUD exitoso."""
        try:
            authors = await self.services.authors.list_all()
            self._save_cache(authors)
        except ApiError:
            # La operación CRUD ya fue exitosa; no convertirla en un fallo
            # por un problema posterior al actualizar la caché.
            pass

    def _row(self, author: Author):
        return [
            ft.Text(
                author.name,
                weight=ft.FontWeight.W_700,
                color=theme.TITLE,
            ),
            ft.Text(author.nationality or "—", size=Size.SMALL),
            ft.Text(str(author.books_count or 0), size=Size.SMALL),
            ft.Row(
                spacing=0,
                controls=[
                    icon_action(
                        ft.Icons.EDIT_OUTLINED,
                        "Editar",
                        lambda e, a=author: self._form(a),
                    ),
                    icon_action(
                        ft.Icons.DELETE_OUTLINE,
                        "Eliminar",
                        lambda e, a=author: self._confirm_delete(a),
                        color=Palette.DANGER,
                    ),
                ],
            ),
        ]

    def _form(self, author: Author | None = None):
        fields = {
            "name": text_field(
                label="Nombre",
                value=author.name if author else "",
                max_length=191,
            ),
            "nationality": text_field(
                label="Nacionalidad",
                value=(author.nationality or "") if author else "",
                max_length=100,
            ),
            "bio": text_field(
                label="Biografía",
                value=(author.bio or "") if author else "",
                multiline=True,
                min_lines=3,
                max_lines=6,
            ),
        }

        def values():
            return {
                key: (control.value or "").strip() or None
                for key, control in fields.items()
            }

        async def save():
            if author:
                await self.services.authors.update(author.id, values())
            else:
                await self.services.authors.create(values())

            await self._refresh_cache()
            await self._table.reload()

            return (
                "Autor actualizado correctamente."
                if author
                else "Autor creado correctamente."
            )

        return form_dialog(
            self.page,
            "Editar autor" if author else "Nuevo autor",
            fields=fields,
            controls=list(fields.values()),
            on_save=save,
            validate=lambda: validators.validate_author(values()),
        )

    def _confirm_delete(self, author: Author):
        async def delete():
            try:
                await self.services.authors.delete(author.id)
            except ApiError as error:
                self.notify(error.message, "error")
                return

            await self._refresh_cache()
            self.notify("Autor eliminado correctamente.", "success")
            await self._table.reload()

        confirm_dialog(
            self.page,
            "Eliminar autor",
            f"¿Eliminar a «{author.name}»? Si tiene libros asociados, no se podrá eliminar.",
            "Eliminar",
            delete,
            danger=True,
        )
