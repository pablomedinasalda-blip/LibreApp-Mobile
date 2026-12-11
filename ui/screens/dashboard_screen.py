
"""Pantalla: Dashboard (panel principal).

Todas las cifras y gráficos salen de GET /resumen.
El último resumen exitoso se conserva en SQLite para consulta offline.
"""

import json
from dataclasses import asdict, field
from typing import Callable

import flet as ft

from models import Summary
from services.api_client import (
    ApiError,
    ConnectionFailedError,
    RequestTimeoutError,
)
from ui import theme
from ui.components import (
    HeroBanner,
    StatusBadge,
    card,
    gold_button,
    muted_text,
    primary_button,
    secondary_button,
)
from ui.formatting import due_label, format_date, format_month
from ui.screens.base import Screen
from ui.theme import LOAN_STATUS_LABELS, Palette, Size, Space
from ui.widgets import (
    bar_chart,
    chart_card,
    line_chart,
    pie_chart,
    section_header,
    stat_card,
    state_view,
)

LOAN_LIMIT = 3
CACHE_KEY = "dashboard_summary"


@ft.control
class DashboardScreen(Screen):
    # Navegación a otra sección por su etiqueta de menú.
    navigate: Callable[[str], None] | None = field(
        default=None,
        metadata={"skip": True},
    )

    def init(self):
        self.title = "Panel principal - LibreApp"
        self.subtitle = "Biblioteca Virtual"
        super().init()

    def build_content(self):
        self._body = ft.Column(
            spacing=self.spacing,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                state_view("loading", "Cargando estadísticas...")
            ],
        )

        return [
            HeroBanner(
                eyebrow_text="Bienvenido a LibreApp",
                title=f"¡Hola, {self.user.name}!",
                subtitle=(
                    "Desde aquí puedes administrar los recursos de tu biblioteca virtual."
                    if self.is_admin
                    else "Consulta tu actividad y descubre nuevos libros para leer."
                ),
                mobile=self.mobile,
            ),
            self._body,
        ]

    def _save_summary_cache(self, summary: Summary):
        """Guarda el resumen serializado y separado por usuario."""
        if not self.local_db or not self.user:
            return

        serialized = json.dumps(
            asdict(summary),
            ensure_ascii=False,
        )

        self.local_db.set_metadata(
            self.user.id,
            CACHE_KEY,
            serialized,
        )

    def _cached_summary(self) -> Summary | None:
        """Recupera el último resumen guardado para el usuario."""
        if not self.local_db or not self.user:
            return None

        serialized = self.local_db.get_metadata(
            self.user.id,
            CACHE_KEY,
        )

        if not serialized:
            return None

        try:
            data = json.loads(serialized)

            if not isinstance(data, dict):
                return None

            return Summary.from_json(data)

        except (ValueError, TypeError, KeyError):
            return None

    async def load(self):
        self._body.controls = [
            state_view("loading", "Cargando estadísticas...")
        ]
        self.update()

        try:
            summary = await self.services.dashboard.summary()
            self._save_summary_cache(summary)

        except (ConnectionFailedError, RequestTimeoutError) as error:
            summary = self._cached_summary()

            if summary is None:
                self._body.controls = [
                    state_view(
                        "error",
                        error.message,
                        on_retry=lambda e: self.page.run_task(self.load),
                    )
                ]
                self.update()
                return

        except ApiError as error:
            self._body.controls = [
                state_view(
                    "error",
                    error.message,
                    on_retry=lambda e: self.page.run_task(self.load),
                )
            ]
            self.update()
            return

        self._body.controls = (
            self._admin(summary)
            if self.is_admin
            else self._reader(summary)
        )
        self.update()

    def _refresh_button(self):
        return secondary_button(
            "Actualizar",
            icon=ft.Icons.REFRESH,
            on_click=lambda e: self.page.run_task(self.load),
        )

    def _go(self, label: str):
        return lambda e: self.navigate(label) if self.navigate else None

    # ---------------------------------------------------------- administrador

    def _admin(self, s: Summary) -> list[ft.Control]:
        loans = s.loans

        cards = [
            stat_card("Usuarios", s.users.get("total"), ft.Icons.PERSON_OUTLINE, self.mobile),
            stat_card("Libros", s.books.get("total"), ft.Icons.MENU_BOOK_OUTLINED, self.mobile),
            stat_card("Autores", s.authors.get("total"), ft.Icons.EDIT_OUTLINED, self.mobile),
            stat_card("Categorías", s.categories.get("total"), ft.Icons.GRID_VIEW, self.mobile),
            stat_card("Préstamos activos", loans.get("active"), ft.Icons.SWAP_HORIZ, self.mobile),
            stat_card("Solicitudes pendientes", loans.get("pending"), ft.Icons.SCHEDULE, self.mobile),
            stat_card(
                "Préstamos vencidos",
                loans.get("overdue"),
                ft.Icons.PRIORITY_HIGH,
                self.mobile,
                highlight=Palette.DANGER if loans.get("overdue") else None,
            ),
            stat_card(
                "Ejemplares disponibles",
                s.books.get("available_copies"),
                ft.Icons.INVENTORY_2_OUTLINED,
                self.mobile,
            ),
        ]

        status_data = [
            (LOAN_STATUS_LABELS[k], loans.get(k, 0))
            for k in ("pending", "active", "overdue", "returned", "rejected")
        ]
        category_data = [
            (c["name"], c["books_count"])
            for c in s.books_by_category
        ]
        month_data = [
            (format_month(m["month"]), m["total"])
            for m in s.loans_by_month
        ]

        return [
            section_header(
                "Estadísticas generales",
                "Resumen del estado actual de LibreApp.",
                [self._refresh_button()],
            ),
            ft.ResponsiveRow(
                cards,
                spacing=Space.L,
                run_spacing=Space.L,
            ),
            ft.ResponsiveRow(
                spacing=Space.L,
                run_spacing=Space.L,
                controls=[
                    chart_card(
                        "Préstamos por estado (BarChart)",
                        bar_chart(status_data),
                        f"{loans.get('total', 0)} préstamos en total.",
                        self.mobile,
                    ),
                    chart_card(
                        "Libros por categoría (PieChart)",
                        pie_chart(category_data),
                        (
                            f"{s.books.get('total', 0)} libros en "
                            f"{s.categories.get('total', 0)} categorías."
                        ),
                        self.mobile,
                    ),
                    chart_card(
                        "Solicitudes por mes (LineChart)",
                        line_chart(month_data),
                        "Préstamos solicitados en los últimos 6 meses.",
                        self.mobile,
                        col={"xs": 12},
                    ),
                ],
            ),
            ft.ResponsiveRow(
                spacing=Space.L,
                run_spacing=Space.L,
                controls=[
                    self._recent_loans(s),
                    self._recent_books(s),
                ],
            ),
            section_header("Accesos administrativos"),
            ft.Row(
                wrap=True,
                spacing=Space.M,
                run_spacing=Space.M,
                controls=[
                    primary_button(
                        "Gestionar libros",
                        icon=ft.Icons.MENU_BOOK_OUTLINED,
                        on_click=self._go("Libros"),
                    ),
                    primary_button(
                        "Gestionar autores",
                        icon=ft.Icons.PERSON_OUTLINE,
                        on_click=self._go("Autores"),
                    ),
                    primary_button(
                        "Gestionar categorías",
                        icon=ft.Icons.GRID_VIEW,
                        on_click=self._go("Categorías"),
                    ),
                    gold_button(
                        "Gestionar préstamos",
                        icon=ft.Icons.SWAP_HORIZ,
                        on_click=self._go("Préstamos"),
                    ),
                ],
            ),
        ]

    def _recent_loans(self, s: Summary) -> ft.Container:
        rows = [
            ft.Row(
                [
                    ft.Column(
                        [
                            ft.Text(
                                loan["book"]["title"],
                                weight=ft.FontWeight.W_700,
                                color=theme.TITLE,
                                size=Size.NAV,
                            ),
                            muted_text(
                                (
                                    f"{loan['user']['name']} · "
                                    f"{format_date(loan['created_at'])}"
                                ),
                                size=Size.SMALL,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    StatusBadge(status=loan["status"]),
                ]
            )
            for loan in s.recent_loans
        ] or [state_view("empty", "Todavía no hay préstamos.")]

        return card(
            ft.Column(
                [
                    ft.Text(
                        "Últimos préstamos",
                        size=Size.BODY + 1,
                        weight=ft.FontWeight.W_800,
                        color=theme.TITLE,
                    ),
                    *rows,
                ],
                spacing=Space.M,
            ),
            mobile=self.mobile,
            col={"xs": 12, "lg": 6},
        )

    def _recent_books(self, s: Summary) -> ft.Container:
        rows = [
            ft.Column(
                [
                    ft.Text(
                        book["title"],
                        weight=ft.FontWeight.W_700,
                        color=theme.TITLE,
                        size=Size.NAV,
                    ),
                    muted_text(
                        (
                            f"{book.get('author') or '—'} · registrado el "
                            f"{format_date(book['created_at'])}"
                        ),
                        size=Size.SMALL,
                    ),
                ],
                spacing=2,
            )
            for book in s.recent_books
        ] or [state_view("empty", "Todavía no hay libros.")]

        return card(
            ft.Column(
                [
                    ft.Text(
                        "Últimos libros registrados",
                        size=Size.BODY + 1,
                        weight=ft.FontWeight.W_800,
                        color=theme.TITLE,
                    ),
                    *rows,
                ],
                spacing=Space.M,
            ),
            mobile=self.mobile,
            col={"xs": 12, "lg": 6},
        )

    # ------------------------------------------------------------------ lector

    def _reader(self, s: Summary) -> list[ft.Control]:
        mine = s.me.get("loans", {})
        in_use = mine.get("active", 0) + mine.get("overdue", 0)

        cards = [
            stat_card("Préstamos activos", mine.get("active"), ft.Icons.SWAP_HORIZ, self.mobile),
            stat_card("Solicitudes pendientes", mine.get("pending"), ft.Icons.SCHEDULE, self.mobile),
            stat_card("Libros devueltos", mine.get("returned"), ft.Icons.CHECK, self.mobile),
            stat_card(
                "Préstamos vencidos",
                mine.get("overdue"),
                ft.Icons.PRIORITY_HIGH,
                self.mobile,
                highlight=Palette.DANGER if mine.get("overdue") else None,
            ),
        ]

        limit = card(
            ft.Column(
                spacing=Space.S,
                controls=[
                    ft.Text(
                        "Límite de préstamos",
                        size=Size.BODY + 1,
                        weight=ft.FontWeight.W_800,
                        color=theme.TITLE,
                    ),
                    muted_text(
                        f"Tienes {in_use} de {LOAN_LIMIT} préstamos activos o vencidos permitidos."
                    ),
                    ft.ProgressBar(
                        value=min(in_use / LOAN_LIMIT, 1),
                        color=(
                            Palette.DANGER
                            if in_use >= LOAN_LIMIT
                            else Palette.GOLD
                        ),
                        bgcolor=theme.BORDER,
                        height=10,
                        border_radius=5,
                    ),
                ],
            ),
            mobile=self.mobile,
            col={"xs": 12, "lg": 6},
        )

        upcoming = [
            ft.Row(
                [
                    ft.Column(
                        [
                            ft.Text(
                                item["book"]["title"],
                                weight=ft.FontWeight.W_700,
                                color=theme.TITLE,
                                size=Size.NAV,
                            ),
                            muted_text(
                                (
                                    f"Vence el {format_date(item['due_date'])} · "
                                    f"{due_label(item['due_date'])}"
                                ),
                                size=Size.SMALL,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    StatusBadge(status=item["status"]),
                ]
            )
            for item in s.me.get("upcoming_returns", [])
        ] or [muted_text("No tienes devoluciones pendientes.")]

        month_data = [
            (format_month(item["month"]), item["total"])
            for item in s.loans_by_month
        ]

        return [
            section_header(
                "Mi actividad",
                "Consulta el estado de tus préstamos.",
                [self._refresh_button()],
            ),
            ft.ResponsiveRow(
                cards,
                spacing=Space.L,
                run_spacing=Space.L,
            ),
            ft.ResponsiveRow(
                spacing=Space.L,
                run_spacing=Space.L,
                controls=[
                    limit,
                    card(
                        ft.Column(
                            [
                                ft.Text(
                                    "Próximas devoluciones",
                                    size=Size.BODY + 1,
                                    weight=ft.FontWeight.W_800,
                                    color=theme.TITLE,
                                ),
                                *upcoming,
                            ],
                            spacing=Space.M,
                        ),
                        mobile=self.mobile,
                        col={"xs": 12, "lg": 6},
                    ),
                    chart_card(
                        "Mis solicitudes por mes (LineChart)",
                        line_chart(month_data),
                        "Tus préstamos solicitados en los últimos 6 meses.",
                        self.mobile,
                        col={"xs": 12, "lg": 6},
                    ),
                    self._recent_loans(s),
                ],
            ),
            section_header("Explora tu biblioteca"),
            ft.Row(
                wrap=True,
                spacing=Space.M,
                run_spacing=Space.M,
                controls=[
                    primary_button(
                        "Explorar catálogo",
                        icon=ft.Icons.MENU_BOOK_OUTLINED,
                        on_click=self._go("Catálogo"),
                    ),
                    gold_button(
                        "Mis préstamos",
                        icon=ft.Icons.SWAP_HORIZ,
                        on_click=self._go("Mis préstamos"),
                    ),
                ],
            ),
        ]
