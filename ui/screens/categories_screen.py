
"""Pantalla: Categorías con caché offline.

- Listado con búsqueda, número de libros y gráficos.
- Administrador: crear, editar y eliminar.
- La caché permite consultar categorías y gráficos sin conexión.
"""

from dataclasses import asdict
from math import ceil

import flet as ft

import validators
from models import Category, PaginatedResult
from services.api_client import (
    ApiError,
    ConnectionFailedError,
    RequestTimeoutError,
    ValidationError,
)
from ui import theme
from ui.components import card, confirm_dialog, primary_button, text_field
from ui.screens.base import Screen
from ui.theme import Palette, Size, Space
from ui.widgets import (
    Column,
    DataTableView,
    SearchField,
    search_text,
    bar_chart,
    chart_card,
    detail_row,
    form_dialog,
    icon_action,
    pie_chart,
    section_header,
    state_view,
)


LOCAL_PAGE_SIZE = 15
CACHE_RESOURCE = "categories"


@ft.control
class CategoriesScreen(Screen):
    def init(self):
        self.title = "Gestión de categorías" if self.is_admin else "Categorías"
        self.subtitle = "Clasificación de los libros de la biblioteca."
        super().init()

    def build_content(self):
        self._search = SearchField(
            hint="Buscar por nombre o slug...",
            on_search=lambda q: self._table.reload(reset_page=True),
        )

        self._table = DataTableView(
            columns_spec=[
                Column("Nombre"),
                Column("Slug"),
                Column("Descripción"),
                Column("Libros", numeric=True),
                Column("Acciones"),
            ],
            fetch=self._fetch_categories,
            row_cells=self._row,
            empty_message="No hay categorías que coincidan con la búsqueda.",
        )

        self._charts = ft.ResponsiveRow(
            spacing=Space.L,
            run_spacing=Space.L,
            controls=[
                ft.Container(state_view("loading"), col=12)
            ],
        )

        actions = (
            [
                primary_button(
                    "Nueva categoría",
                    icon=ft.Icons.ADD,
                    on_click=lambda e: self._form(),
                )
            ]
            if self.is_admin
            else []
        )

        return [
            section_header(
                "Libros por categoría",
                "Distribución calculada con el número de libros de cada categoría.",
            ),
            self._charts,
            card(self._search, mobile=self.mobile),
            section_header("Categorías registradas", actions=actions),
            self._table,
        ]

    async def load(self):
        await self._load_charts()

    def _save_cache(self, categories: list[Category]):
        if not self.local_db or not self.user:
            return

        self.local_db.clear_resource(self.user.id, CACHE_RESOURCE)
        self.local_db.save_records(
            self.user.id,
            CACHE_RESOURCE,
            [asdict(category) for category in categories],
        )

    def _cached_categories(self) -> list[Category]:
        if not self.local_db or not self.user:
            return []

        records = self.local_db.get_records(self.user.id, CACHE_RESOURCE)
        return [Category.from_json(record) for record in records]

    async def _fetch_categories(self, page, sort, direction):
        search = search_text(self._search) or None

        try:
            return await self.services.categories.list(
                page=page,
                search=search,
            )
        except (ConnectionFailedError, RequestTimeoutError):
            categories = self._cached_categories()

            if not categories:
                raise

            return self._paginate_local(
                categories,
                page,
                search,
                sort,
                direction,
            )

    @staticmethod
    def _paginate_local(categories, page, search, sort, direction):
        """Filtra y pagina categorías almacenadas en SQLite."""
        if search:
            term = search.casefold()
            categories = [
                category
                for category in categories
                if term in category.name.casefold()
                or term in (category.slug or "").casefold()
            ]

        if sort:
            reverse = direction == "desc"
            categories = sorted(
                categories,
                key=lambda category: str(
                    getattr(category, sort, "") or ""
                ).casefold(),
                reverse=reverse,
            )
        else:
            categories = sorted(
                categories,
                key=lambda category: category.name.casefold(),
            )

        total = len(categories)
        last_page = max(1, ceil(total / LOCAL_PAGE_SIZE))
        current_page = min(max(1, page), last_page)
        start = (current_page - 1) * LOCAL_PAGE_SIZE

        return PaginatedResult(
            items=categories[start:start + LOCAL_PAGE_SIZE],
            current_page=current_page,
            last_page=last_page,
            per_page=LOCAL_PAGE_SIZE,
            total=total,
        )

    async def _load_charts(self):
        try:
            categories = await self.services.categories.list_all()
            self._save_cache(categories)

        except (ConnectionFailedError, RequestTimeoutError) as error:
            categories = self._cached_categories()

            if not categories:
                self._charts.controls = [
                    ft.Container(state_view("error", error.message), col=12)
                ]
                self.update()
                return

        except ApiError as error:
            self._charts.controls = [
                ft.Container(state_view("error", error.message), col=12)
            ]
            self.update()
            return

        data = sorted(
            (
                (category.name, category.books_count or 0)
                for category in categories
            ),
            key=lambda item: -item[1],
        )

        self._charts.controls = [
            chart_card(
                "Distribución de libros (PieChart)",
                pie_chart(data),
                mobile=self.mobile,
            ),
            chart_card(
                "Comparativo por categoría (BarChart)",
                bar_chart(data[:8]),
                "Las 8 categorías con más libros.",
                mobile=self.mobile,
            ),
        ]

        self.update()

    def _row(self, category: Category):
        actions = [
            icon_action(
                ft.Icons.LIBRARY_BOOKS_OUTLINED,
                "Ver libros",
                lambda e, c=category: self.page.run_task(self._books, c),
            )
        ]

        if self.is_admin:
            actions += [
                icon_action(
                    ft.Icons.EDIT_OUTLINED,
                    "Editar",
                    lambda e, c=category: self._form(c),
                ),
                icon_action(
                    ft.Icons.DELETE_OUTLINE,
                    "Eliminar",
                    lambda e, c=category: self._confirm_delete(c),
                    color=Palette.DANGER,
                ),
            ]

        return [
            ft.Text(
                category.name,
                weight=ft.FontWeight.W_700,
                color=theme.TITLE,
            ),
            ft.Text(
                category.slug,
                size=Size.SMALL,
                font_family="monospace",
            ),
            ft.Text(
                category.description or "—",
                size=Size.SMALL,
                max_lines=2,
                width=260,
            ),
            ft.Text(str(category.books_count or 0), size=Size.SMALL),
            ft.Row(actions, spacing=0),
        ]

    async def _refresh(self):
        await self._table.reload()
        await self._load_charts()

    async def _books(self, category: Category):
        """Libros agrupados en la categoría (GET /books?category_id=)."""
        try:
            result = await self.services.books.list(
                category_id=category.id,
                per_page=100,
                sort="title",
                direction="asc",
            )
        except ApiError as error:
            self.notify(error.message, "error")
            return

        rows = [
            detail_row(
                book.title,
                (
                    f"{book.author.name if book.author else '—'} · "
                    f"{book.copies_available}/{book.copies_total} disponibles"
                    f"{'' if book.active else ' · inactivo'}"
                ),
            )
            for book in result.items
        ] or [
            state_view("empty", "Esta categoría todavía no tiene libros.")
        ]

        dialog = ft.AlertDialog(
            title=ft.Text(
                f"{category.name} · {result.total} "
                f"libro{'s' if result.total != 1 else ''}"
            ),
            content=ft.Container(
                width=560,
                content=ft.Column(
                    rows,
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                    spacing=Space.S,
                ),
            ),
            actions=[
                ft.TextButton(
                    content="Cerrar",
                    on_click=lambda e: self._close(dialog),
                )
            ],
        )

        self.page.show_dialog(dialog)

    def _form(self, category: Category | None = None):
        fields = {
            "name": text_field(
                label="Nombre",
                value=category.name if category else "",
                max_length=191,
            ),
            "slug": text_field(
                label="Slug",
                value=category.slug if category else "",
                read_only=True,
                helper="Se genera a partir del nombre.",
            ),
            "description": text_field(
                label="Descripción",
                value=(category.description or "") if category else "",
                multiline=True,
                min_lines=2,
                max_lines=5,
            ),
        }

        def update_slug(e):
            fields["slug"].value = validators.slugify(
                fields["name"].value or ""
            )
            fields["slug"].update()

        fields["name"].on_change = update_slug

        def values():
            return {
                "name": (fields["name"].value or "").strip(),
                "slug": (fields["slug"].value or "").strip(),
                "description": (
                    (fields["description"].value or "").strip() or None
                ),
            }

        async def save():
            try:
                if category:
                    await self.services.categories.update(
                        category.id,
                        values(),
                    )
                else:
                    await self.services.categories.create(values())

            except ValidationError as error:
                if (
                    error.field_error("slug")
                    and not error.field_error("name")
                ):
                    error.errors["name"] = [
                        "Ya existe una categoría con ese nombre."
                    ]
                raise

            await self._refresh()

            return (
                "Categoría actualizada correctamente."
                if category
                else "Categoría creada correctamente."
            )

        return form_dialog(
            self.page,
            "Editar categoría" if category else "Nueva categoría",
            fields=fields,
            controls=list(fields.values()),
            on_save=save,
            validate=lambda: validators.validate_category(values()),
        )

    def _confirm_delete(self, category: Category):
        async def delete():
            try:
                await self.services.categories.delete(category.id)
            except ApiError as error:
                self.notify(error.message, "error")
                return

            self.notify("Categoría eliminada correctamente.", "success")
            await self._refresh()

        confirm_dialog(
            self.page,
            "Eliminar categoría",
            (
                f"¿Eliminar «{category.name}»? "
                "Si tiene libros asociados, no se podrá eliminar."
            ),
            "Eliminar",
            delete,
            danger=True,
        )

    def _close(self, dialog):
        dialog.open = False
        self.page.update()
