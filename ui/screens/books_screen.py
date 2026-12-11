"""Pantalla: Libros (administrador) / Catálogo (lector).

- Administrador: DataTable con búsqueda, filtros (categoría, estado,
  disponibilidad), ordenación y paginación en el servidor; crear, editar y
  eliminar (409 si el libro tiene préstamos).
- Lector: catálogo en tarjetas con portada; la API solo le devuelve libros
  activos. Desde el detalle solicita préstamos.
- Modo offline: guarda el catálogo consultado en SQLite y permite
  recuperarlo cuando no hay conexión.
"""

import json
import validators
import flet as ft

from dataclasses import asdict
from datetime import datetime, timezone

from models import Book
from services.api_client import (
    ApiError,
    ConnectionFailedError,
    RequestTimeoutError,
)
from ui import theme
from ui.components import (
    HeroBanner,
    card,
    confirm_dialog,
    muted_text,
    primary_button,
    secondary_button,
    text_field,
)
from ui.formatting import format_number
from ui.screens.base import Screen
from ui.screens.book_form import open_book_form
from ui.theme import Palette, Radius, Size, Space
from ui.widgets import (
    Column,
    DataTableView,
    SearchField,
    search_text,
    alert_banner,
    chip,
    detail_row,
    dropdown_value,
    icon_action,
    section_header,
    select_field,
    state_view,
)

LOAN_LIMIT = 3
CATALOG_PAGE_SIZE = 12


def availability_chip(book: Book) -> ft.Container:
    if not book.active:
        return chip("Inactivo", "#f1f5f9", "#475569")

    if book.copies_available > 0:
        return chip(
            f"{book.copies_available} disponible"
            f"{'s' if book.copies_available != 1 else ''}",
            "#e1f5eb",
            "#13764d",
        )

    return chip("Sin ejemplares", "#fde8e8", "#b83232")


def cover(book: Book, height: int = 220) -> ft.Container:
    """Portada (URL firmada de la API) o símbolo de libro de la web."""

    placeholder = ft.Column(
        [
            ft.Icon(
                ft.Icons.MENU_BOOK_OUTLINED,
                size=48,
                color=Palette.GOLD,
            ),
            muted_text("Sin portada", size=Size.SMALL),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        alignment=ft.MainAxisAlignment.CENTER,
    )

    content = (
        ft.Image(
            src=book.cover_url,
            fit=ft.BoxFit.CONTAIN,
            error_content=placeholder,
            height=height,
        )
        if book.cover_url
        else placeholder
    )

    return ft.Container(
        height=height,
        bgcolor=Palette.BG,
        border_radius=Radius.BUTTON,
        alignment=ft.Alignment.CENTER,
        content=content,
    )


@ft.control
class BooksScreen(Screen):

    def init(self):
        if self.is_admin:
            self.title = "Gestión de libros"
            self.subtitle = "Inventario de libros de la biblioteca."

        self.categories = []
        self.catalog_page = 1

        super().init()

    def header(self):
        if self.is_admin:
            return super().header()

        return [
            HeroBanner(
                eyebrow_text="Descubre nuevas historias",
                title="Catálogo de LibreApp",
                subtitle=(
                    "Explora nuestra colección de libros "
                    "y encuentra tu próxima lectura."
                ),
                mobile=self.mobile,
            )
        ]

    # -------------------------------------------------------------
    # Filtros
    # -------------------------------------------------------------

    def build_content(self):
        self._search = SearchField(
            hint="Buscar por título, ISBN o autor...",
            on_search=self._apply_filters,
        )

        self._category = select_field(
            "Categoría",
            [("all", "Todas las categorías")],
            "all",
            on_change=self._apply_filters,
            width=230,
        )

        self._available = select_field(
            "Disponibilidad",
            [
                ("all", "Todos"),
                ("1", "Con ejemplares disponibles"),
            ],
            "all",
            on_change=self._apply_filters,
            width=230,
        )

        filters = [
            self._category,
            self._available,
        ]

        if self.is_admin:
            self._status = select_field(
                "Estado",
                [
                    ("all", "Todos"),
                    ("1", "Activos"),
                    ("0", "Inactivos"),
                ],
                "all",
                on_change=self._apply_filters,
                width=160,
            )

            filters.append(self._status)

            self._table = DataTableView(
                columns_spec=[
                    Column("Título", "title"),
                    Column("ISBN", "isbn"),
                    Column("Autor"),
                    Column("Categoría"),
                    Column("Año", "year", numeric=True),
                    Column("Ejemplares", "copies_available", numeric=True),
                    Column("Estado"),
                    Column("Acciones"),
                ],
                fetch=self._fetch_table,
                row_cells=self._row,
                default_sort="created_at",
            )

            results = self._table

            actions = [
                primary_button(
                    "Nuevo libro",
                    icon=ft.Icons.ADD,
                    on_click=self._create,
                )
            ]

        else:
            self._count = chip(
                "",
                Palette.GOLD_SOFT,
                Palette.GOLD_TEXT,
            )

            self._grid = ft.ResponsiveRow(
                spacing=Space.L,
                run_spacing=Space.L,
            )

            self._pager = ft.Row(
                alignment=ft.MainAxisAlignment.CENTER,
                wrap=True,
            )

            self._results = ft.Container(
                content=state_view(
                    "loading",
                    "Cargando catálogo...",
                )
            )

            results = ft.Column(
                [
                    self._results,
                    self._pager,
                ],
                spacing=Space.L,
            )

            actions = [self._count]

        return [
            card(
                ft.Column(
                    [
                        self._search,
                        ft.Row(
                            filters,
                            wrap=True,
                            spacing=Space.M,
                            run_spacing=Space.M,
                        ),
                    ],
                    spacing=Space.M,
                ),
                mobile=self.mobile,
            ),
            section_header(
                "Libros registrados"
                if self.is_admin
                else "Nuestra colección",
                actions=actions,
            ),
            results,
        ]

    async def load(self):
        try:
            self.categories = await self.services.categories.list_all()

            self._category.options = [
                ft.DropdownOption(
                    key="all",
                    text="Todas las categorías",
                )
            ] + [
                ft.DropdownOption(
                    key=str(category.id),
                    text=category.name,
                )
                for category in self.categories
            ]

            self.update()

        except ApiError:
            # El filtro queda con todas las categorías.
            pass

        if not self.is_admin:
            await self._load_catalog()

    def _filters(self) -> dict:
        params = {
            "search": search_text(self._search) or None,
            "category_id": dropdown_value(self._category),
            "available": (
                True
                if self._available.value == "1"
                else None
            ),
        }

        if (
            self.is_admin
            and self._status.value in ("0", "1")
        ):
            params["active"] = self._status.value == "1"

        return params

    async def _apply_filters(self, e=None):
        if self.is_admin:
            await self._table.reload(reset_page=True)
        else:
            self.catalog_page = 1
            await self._load_catalog()

    # -------------------------------------------------------------
    # Administrador
    # -------------------------------------------------------------

    async def _fetch_table(self, page, sort, direction):
        return await self.services.books.list(
            page=page,
            sort=sort,
            direction=direction,
            **self._filters(),
        )

    def _row(self, book: Book) -> list[ft.Control]:
        return [
            ft.Text(
                book.title,
                weight=ft.FontWeight.W_700,
                color=theme.TITLE,
                max_lines=2,
                width=200,
            ),
            ft.Text(
                book.isbn,
                size=Size.SMALL,
            ),
            ft.Text(
                book.author.name if book.author else "—",
                size=Size.SMALL,
            ),
            ft.Text(
                book.category.name if book.category else "—",
                size=Size.SMALL,
            ),
            ft.Text(
                str(book.year or "—"),
                size=Size.SMALL,
            ),
            ft.Text(
                f"{book.copies_available}/{book.copies_total}",
                size=Size.SMALL,
            ),
            availability_chip(book),
            ft.Row(
                spacing=0,
                controls=[
                    icon_action(
                        ft.Icons.VISIBILITY_OUTLINED,
                        "Ver detalle",
                        lambda e, b=book: self._detail(b),
                    ),
                    icon_action(
                        ft.Icons.EDIT_OUTLINED,
                        "Editar",
                        lambda e, b=book: self.page.run_task(
                            self._edit,
                            b,
                        ),
                    ),
                    icon_action(
                        ft.Icons.DELETE_OUTLINE,
                        "Eliminar",
                        lambda e, b=book: self._confirm_delete(b),
                        color=Palette.DANGER,
                    ),
                ],
            ),
        ]

    async def _create(self, e=None):
        return await open_book_form(
            self.page,
            self.services,
            on_saved=self._refresh,
        )

    async def _edit(self, book: Book):
        await open_book_form(
            self.page,
            self.services,
            book=book,
            on_saved=self._refresh,
        )

    async def _refresh(self):
        if self.is_admin:
            await self._table.reload()
        else:
            await self._load_catalog()

    def _confirm_delete(self, book: Book):
        async def delete():
            try:
                await self.services.books.delete(book.id)

            except ApiError as error:
                self.notify(
                    error.message,
                    "error",
                )
                return

            self.notify(
                "Libro eliminado correctamente.",
                "success",
            )

            await self._refresh()

        confirm_dialog(
            self.page,
            "Eliminar libro",
            (
                f"¿Eliminar «{book.title}»? "
                "Esta acción no se puede deshacer. "
                "Si el libro tiene préstamos asociados, "
                "no se podrá eliminar."
            ),
            "Eliminar",
            delete,
            danger=True,
        )

    # -------------------------------------------------------------
    # Lector: catálogo y SQLite
    # -------------------------------------------------------------

    async def _load_catalog(self):
        self._results.content = state_view(
            "loading",
            "Cargando catálogo...",
        )

        self._pager.controls = []
        self.update()

        filters = self._filters()

        # Cada página y combinación de filtros tiene su propia caché.
        cache_resource = (
            "books_catalog:"
            f"{self.catalog_page}:"
            f"{json.dumps(filters, sort_keys=True, ensure_ascii=False)}"
        )

        try:
            result = await self.services.books.list(
                page=self.catalog_page,
                per_page=CATALOG_PAGE_SIZE,
                sort="title",
                direction="asc",
                **filters,
            )

            # Guardar la respuesta de la API en SQLite.
            if (
                self.local_db is not None
                and self.user is not None
            ):
                try:
                    self.local_db.clear_resource(
                        self.user.id,
                        cache_resource,
                    )

                    self.local_db.save_records(
                        self.user.id,
                        cache_resource,
                        [
                            asdict(book)
                            for book in result.items
                        ],
                    )

                    self.local_db.set_metadata(
                        self.user.id,
                        "books_last_sync",
                        datetime.now(timezone.utc).isoformat(),
                    )

                except Exception as cache_error:
                    self.notify(
                        "Los libros se cargaron, pero no se pudieron "
                        f"guardar localmente: {cache_error}",
                        "warning",
                    )

            items = result.items
            total = result.total
            current_page = result.current_page
            last_page = result.last_page
            has_next = result.has_next
            offline = False

        except (
            ConnectionFailedError,
            RequestTimeoutError,
        ):
            # Recuperar la copia local si falla la conexión.
            records = []

            if (
                self.local_db is not None
                and self.user is not None
            ):
                records = self.local_db.get_records(
                    self.user.id,
                    cache_resource,
                )

            if not records:
                self._results.content = state_view(
                    "error",
                    (
                        "No hay conexión y todavía no existen "
                        "libros guardados para esta búsqueda."
                    ),
                    on_retry=lambda e: self.page.run_task(
                        self._load_catalog
                    ),
                )

                self.update()
                return

            items = [
                Book.from_json(record)
                for record in records
            ]

            total = len(items)
            current_page = self.catalog_page
            last_page = self.catalog_page
            has_next = False
            offline = True

        except ApiError as error:
            # No usar datos antiguos ante errores de autenticación,
            # permisos o errores del servidor.
            self._results.content = state_view(
                "error",
                error.message,
                on_retry=lambda e: self.page.run_task(
                    self._load_catalog
                ),
            )

            self.update()
            return

        self._count.content.value = (
            f"{format_number(total)} libro"
            f"{'s' if total != 1 else ''} "
            f"{'disponible' if offline else 'encontrado'}"
            f"{'s' if total != 1 else ''}"
            f"{' (sin conexión)' if offline else ''}"
        )

        if not items:
            self._results.content = state_view(
                "empty",
                (
                    "No se encontraron libros. "
                    "Prueba con otra búsqueda o categoría."
                ),
            )

        else:
            self._grid.controls = [
                self._book_card(book)
                for book in items
            ]

            self._results.content = self._grid

            # La paginación se muestra cuando la API está disponible.
            if not offline and last_page > 1:
                self._pager.controls = [
                    secondary_button(
                        "Anterior",
                        icon=ft.Icons.CHEVRON_LEFT,
                        on_click=lambda e: self.page.run_task(
                            self._go,
                            -1,
                        ),
                        disabled=current_page <= 1,
                    ),
                    muted_text(
                        f"Página {current_page} de {last_page}",
                        size=Size.SMALL,
                    ),
                    secondary_button(
                        "Siguiente",
                        icon=ft.Icons.CHEVRON_RIGHT,
                        on_click=lambda e: self.page.run_task(
                            self._go,
                            1,
                        ),
                        disabled=not has_next,
                    ),
                ]

        self.update()

    async def _go(self, step: int):
        self.catalog_page = max(
            1,
            self.catalog_page + step,
        )

        await self._load_catalog()

    def _book_card(self, book: Book) -> ft.Container:
        return ft.Container(
            col={
                "xs": 12,
                "sm": 6,
                "md": 4,
                "xl": 3,
            },
            on_click=lambda e, b=book: self._detail(b),
            content=card(
                ft.Column(
                    spacing=Space.S,
                    controls=[
                        cover(
                            book,
                            height=200 if self.mobile else 230,
                        ),
                        ft.Text(
                            book.title,
                            size=Size.BODY + 1,
                            weight=ft.FontWeight.W_800,
                            color=theme.TITLE,
                            max_lines=2,
                        ),
                        muted_text(
                            f"Autor: "
                            f"{book.author.name if book.author else '—'}"
                        ),
                        muted_text(
                            f"Categoría: "
                            f"{book.category.name if book.category else '—'}"
                        ),
                        ft.Row([
                            availability_chip(book),
                        ]),
                    ],
                ),
                mobile=self.mobile,
            ),
        )

    # -------------------------------------------------------------
    # Detalle del libro
    # -------------------------------------------------------------

    def _detail(self, book: Book):
        self.page.run_task(
            self._show_detail,
            book,
        )

    async def _show_detail(self, book: Book):
        offline = False

        try:
            # Consultar los datos actuales cuando hay conexión.
            book = await self.services.books.get(book.id)

        except (
            ConnectionFailedError,
            RequestTimeoutError,
        ):
            # El libro de la tarjeta ya procede de la caché local
            # o de la consulta anterior del catálogo.
            offline = True

        except ApiError as error:
            self.notify(
                error.message,
                "error",
            )
            return

        info = ft.Column(
            spacing=6,
            tight=True,
            controls=[
                detail_row(
                    "Autor",
                    book.author.name if book.author else None,
                ),
                detail_row(
                    "Categoría",
                    book.category.name if book.category else None,
                ),
                detail_row(
                    "ISBN",
                    book.isbn,
                ),
                detail_row(
                    "Año",
                    book.year,
                ),
                detail_row(
                    "Ejemplares",
                    (
                        f"{book.copies_available} disponibles "
                        f"de {book.copies_total}"
                    ),
                ),
                ft.Row([
                    availability_chip(book),
                ]),
                ft.Text(
                    book.description or "Sin descripción.",
                    size=Size.NAV,
                    color=theme.TEXT,
                ),
            ],
        )

        extra: list[ft.Control] = []

        actions: list[ft.Control] = [
            ft.TextButton(
                content="Cerrar",
                on_click=lambda e: self._close(dialog),
            )
        ]

        if offline and self.is_admin:
            extra.append(
                alert_banner(
                    (
                        "Estás sin conexión. Puedes consultar "
                        "los datos guardados. Las funciones de "
                        "administración requieren internet."
                    ),
                    "warning",
                )
            )

        elif self.is_admin:
            actions = [
                secondary_button(
                    "Editar",
                    icon=ft.Icons.EDIT_OUTLINED,
                    on_click=lambda e: (
                        self._close(dialog),
                        self.page.run_task(self._edit, book),
                    ),
                ),
                *actions,
            ]

        else:
            extra, request_actions = await self._request_section(
                book,
                lambda: self._close(dialog),
                offline=offline,
            )

            actions = request_actions + actions

        dialog = ft.AlertDialog(
            title=ft.Text(book.title),
            content=ft.Container(
                width=560,
                content=ft.Column(
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                    spacing=Space.L,
                    controls=[
                        cover(book, height=240),
                        info,
                        *extra,
                    ],
                ),
            ),
            actions=actions,
            actions_alignment=ft.MainAxisAlignment.END,
        )

        self.page.show_dialog(dialog)

    # -------------------------------------------------------------
    # Solicitudes de préstamo
    # -------------------------------------------------------------

    async def _request_section(
        self,
        book: Book,
        close,
        offline: bool = False,
    ) -> tuple[list[ft.Control], list[ft.Control]]:
        """Prepara una solicitud online o la guarda en SQLite offline."""

        alerts: list[ft.Control] = []
        blocked = False

        if not offline:
            try:
                me = (
                    await self.services.dashboard.summary()
                ).me.get("loans", {})

                in_use = (
                    me.get("active", 0)
                    + me.get("overdue", 0)
                )

                if in_use >= LOAN_LIMIT:
                    alerts.append(
                        alert_banner(
                            (
                                f"Ya tienes {in_use} préstamos activos "
                                f"o vencidos (máximo {LOAN_LIMIT}). "
                                "Devuelve uno para solicitar otro."
                            ),
                            "error",
                        )
                    )
                    blocked = True

                elif me.get("overdue"):
                    alerts.append(
                        alert_banner(
                            (
                                "Tienes préstamos vencidos. "
                                "Devuélvelos lo antes posible."
                            ),
                            "warning",
                        )
                    )

            except (
                ConnectionFailedError,
                RequestTimeoutError,
            ):
                # No se puede consultar el resumen. El servidor validará
                # los límites cuando procese la solicitud pendiente.
                offline = True
                alerts.append(
                    alert_banner(
                        (
                            "No se pudo consultar tu resumen. La solicitud "
                            "se guardará en este dispositivo y el servidor "
                            "validará los límites al sincronizar."
                        ),
                        "warning",
                    )
                )

            except ApiError:
                # El backend seguirá validando la solicitud.
                pass

        if book.copies_available < 1:
            alerts.append(
                alert_banner(
                    (
                        "Este libro no tiene ejemplares disponibles "
                        "según los datos guardados."
                        if offline
                        else
                        "Este libro no tiene ejemplares "
                        "disponibles en este momento."
                    ),
                    "error",
                )
            )
            blocked = True

        if offline and not blocked:
            alerts.append(
                alert_banner(
                    (
                        "Estás sin conexión. La solicitud quedará "
                        "pendiente en este dispositivo; todavía no "
                        "ha sido recibida ni aprobada por la biblioteca. "
                        "La disponibilidad y los límites se comprobarán "
                        "cuando vuelva la conexión."
                    ),
                    "warning",
                )
            )

        notes = text_field(
            label="Notas para la biblioteca (opcional)",
            multiline=True,
            min_lines=2,
            max_lines=4,
            max_length=1000,
        )

        async def request(e):
            error_text = validators.validate_loan_notes(
                notes.value
            )

            if error_text:
                notes.error = error_text
                notes.update()
                return

            loan_notes = (notes.value or "").strip() or None

            def enqueue_offline():
                if self.local_db is None or self.user is None:
                    notes.error = (
                        "No se puede guardar la solicitud localmente "
                        "porque el almacenamiento o la sesión no están disponibles."
                    )
                    notes.update()
                    return False

                try:
                    self.local_db.enqueue(
                        self.user.id,
                        "loans.create",
                        {
                            "book_id": int(book.id),
                            "notes": loan_notes,
                        },
                    )
                except Exception as error:
                    notes.error = (
                        "No se pudo guardar la solicitud en el dispositivo: "
                        f"{error}"
                    )
                    notes.update()
                    return False

                close()
                self.notify(
                    (
                        "Solicitud guardada en este dispositivo. "
                        "Está pendiente de sincronización y todavía "
                        "no ha sido recibida ni aprobada."
                    ),
                    "warning",
                )
                return True

            if offline:
                enqueue_offline()
                return

            try:
                await self.services.loans.create(
                    book.id,
                    loan_notes,
                )

            except ConnectionFailedError:
                # No se alcanzó la API: es seguro encolar la operación.
                enqueue_offline()
                return

            except RequestTimeoutError:
                # La API pudo recibirla; no encolar para evitar duplicados.
                notes.error = (
                    "No se pudo confirmar el resultado de la solicitud. "
                    "Conéctate y revisa tus préstamos antes de volver a intentarlo."
                )
                notes.update()
                return

            except ApiError as error:
                notes.error = (
                    error.field_error("book_id")
                    or error.field_error("loan")
                    or error.message
                )
                notes.update()
                return

            close()
            self.notify(
                "Solicitud de préstamo enviada correctamente.",
                "success",
            )
            await self._load_catalog()

        controls = [
            *alerts,
            *([] if blocked else [notes]),
        ]

        actions = (
            []
            if blocked
            else [
                primary_button(
                    "Guardar solicitud offline"
                    if offline
                    else "Solicitar préstamo",
                    icon=ft.Icons.SEND_OUTLINED,
                    on_click=request,
                )
            ]
        )

        return controls, actions

    def _close(self, dialog):
        dialog.open = False
        self.page.update()