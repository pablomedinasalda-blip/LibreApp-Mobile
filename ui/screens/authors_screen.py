"""Pantalla: Autores (administrador). CRUD sobre /authors."""

import flet as ft

import validators
from models import Author
from services.api_client import ApiError
from ui import theme
from ui.components import card, confirm_dialog, primary_button, text_field
from ui.screens.base import Screen
from ui.theme import Palette, Size, Space
from ui.widgets import Column, DataTableView, SearchField, search_text, form_dialog, icon_action, section_header


@ft.control
class AuthorsScreen(Screen):
    def init(self):
        self.title, self.subtitle = "Gestión de autores", "Autores de los libros de la biblioteca."
        super().init()

    def build_content(self):
        self._search = SearchField(hint="Buscar por nombre o nacionalidad...", on_search=lambda q: self._table.reload(reset_page=True))
        self._table = DataTableView(
            columns_spec=[Column("Nombre"), Column("Nacionalidad"), Column("Libros", numeric=True), Column("Acciones")],
            fetch=lambda page, sort, direction: self.services.authors.list(page=page, search=search_text(self._search) or None),
            row_cells=self._row,
            empty_message="No hay autores que coincidan con la búsqueda.",
        )
        return [
            card(self._search, mobile=self.mobile),
            section_header("Autores registrados", actions=[primary_button("Nuevo autor", icon=ft.Icons.ADD, on_click=lambda e: self._form())]),
            self._table,
        ]

    def _row(self, a: Author):
        return [
            ft.Text(a.name, weight=ft.FontWeight.W_700, color=theme.TITLE),
            ft.Text(a.nationality or "—", size=Size.SMALL),
            ft.Text(str(a.books_count or 0), size=Size.SMALL),
            ft.Row(
                spacing=0,
                controls=[
                    icon_action(ft.Icons.EDIT_OUTLINED, "Editar", lambda e, a=a: self._form(a)),
                    icon_action(ft.Icons.DELETE_OUTLINE, "Eliminar", lambda e, a=a: self._confirm_delete(a), color=Palette.DANGER),
                ],
            ),
        ]

    def _form(self, author: Author | None = None):
        f = {
            "name": text_field(label="Nombre", value=author.name if author else "", max_length=191),
            "nationality": text_field(label="Nacionalidad", value=author.nationality or "" if author else "", max_length=100),
            "bio": text_field(label="Biografía", value=author.bio or "" if author else "", multiline=True, min_lines=3, max_lines=6),
        }

        def values():
            return {k: (c.value or "").strip() or None for k, c in f.items()}

        async def save():
            if author:
                await self.services.authors.update(author.id, values())
            else:
                await self.services.authors.create(values())
            await self._table.reload()
            return "Autor actualizado correctamente." if author else "Autor registrado correctamente."

        return form_dialog(
            self.page,
            "Editar autor" if author else "Nuevo autor",
            fields=f,
            controls=list(f.values()),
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
            self.notify(f"El autor «{author.name}» se eliminó correctamente.", "success")
            await self._table.reload()

        confirm_dialog(self.page, "Eliminar autor", f"¿Eliminar a «{author.name}»? Si tiene libros, la API lo impedirá.", "Eliminar", delete, danger=True)
