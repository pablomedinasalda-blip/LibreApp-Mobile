
"""Pantalla: Departamentos de Colombia.

Consume GET /api/v1/departamentos y conserva los 33 departamentos
en SQLite para permitir consultas sin conexión.
"""

from dataclasses import asdict

import flet as ft

from models import Department
from services.api_client import (
    ApiError,
    ConnectionFailedError,
    RequestTimeoutError,
)
from ui import theme
from ui.components import card, muted_text
from ui.formatting import format_number
from ui.screens.base import Screen
from ui.theme import Palette, Size, Space
from ui.widgets import chip, detail_row, select_field, state_view

SORTS = {
    "name": ("Nombre (A-Z)", lambda d: d.name.lower(), False),
    "population": ("Mayor población", lambda d: d.population or 0, True),
    "surface": ("Mayor superficie", lambda d: d.surface or 0, True),
    "municipalities": (
        "Más municipios",
        lambda d: d.municipalities or 0,
        True,
    ),
}

CACHE_RESOURCE = "departments"


@ft.control
class DepartmentsScreen(Screen):
    def init(self):
        self.title = "Departamentos de Colombia"
        self.subtitle = (
            "Información de API Colombia obtenida a través de LibreApp."
        )
        self.departments: list[Department] = []
        super().init()

    def build_content(self):
        self._search = ft.TextField(
            hint_text="Buscar por departamento o capital...",
            prefix_icon=ft.Icons.SEARCH,
            on_change=self._refresh,
            expand=True,
            dense=True,
            border_radius=theme.Radius.INPUT,
            filled=True,
        )

        self._sort = select_field(
            "Ordenar por",
            [(key, value[0]) for key, value in SORTS.items()],
            "name",
            on_change=self._refresh,
            width=220,
        )

        self._summary = muted_text("")
        self._grid = ft.ResponsiveRow(
            spacing=Space.L,
            run_spacing=Space.L,
        )
        self._body = ft.Container(
            content=state_view("loading", "Consultando GET /departamentos...")
        )

        return [
            card(
                ft.Column(
                    [self._search, self._sort],
                    spacing=Space.M,
                ),
                mobile=self.mobile,
            ),
            self._summary,
            self._body,
        ]

    def _save_cache(self, departments: list[Department]):
        """Guarda los departamentos para el usuario actual."""
        if not self.local_db or not self.user:
            return

        self.local_db.clear_resource(
            self.user.id,
            CACHE_RESOURCE,
        )
        self.local_db.save_records(
            self.user.id,
            CACHE_RESOURCE,
            [asdict(department) for department in departments],
        )

    def _cached_departments(self) -> list[Department]:
        """Reconstruye los departamentos almacenados en SQLite."""
        if not self.local_db or not self.user:
            return []

        records = self.local_db.get_records(
            self.user.id,
            CACHE_RESOURCE,
        )

        return [
            Department.from_json(record)
            for record in records
        ]

    async def load(self):
        self._body.content = state_view(
            "loading",
            "Consultando GET /departamentos...",
        )
        self.update()

        try:
            self.departments = await self.services.departments.list()
            self._save_cache(self.departments)

        except (ConnectionFailedError, RequestTimeoutError) as error:
            self.departments = self._cached_departments()

            if not self.departments:
                self._body.content = state_view(
                    "error",
                    error.message,
                    on_retry=lambda e: self.page.run_task(self.load),
                )
                self.update()
                return

        except ApiError as error:
            self._body.content = state_view(
                "error",
                error.message,
                on_retry=lambda e: self.page.run_task(self.load),
            )
            self.update()
            return

        self._refresh()

    def _visible(self) -> list[Department]:
        term = (self._search.value or "").strip().lower()

        items = [
            department
            for department in self.departments
            if (
                not term
                or term in department.name.lower()
                or term in (department.capital or "").lower()
            )
        ]

        _, key, reverse = SORTS.get(
            self._sort.value or "name",
            SORTS["name"],
        )

        return sorted(
            items,
            key=key,
            reverse=reverse,
        )

    def _refresh(self, e=None):
        items = self._visible()
        total_population = sum(
            department.population or 0
            for department in items
        )

        self._summary.value = (
            f"{len(items)} de {len(self.departments)} departamentos"
            f" · población total: {format_number(total_population)}"
        )

        if not items:
            self._body.content = state_view(
                "empty",
                "Ningún departamento coincide con la búsqueda.",
            )
        else:
            self._grid.controls = [
                self._card(department)
                for department in items
            ]
            self._body.content = self._grid

        self.update()

    def _card(self, d: Department) -> ft.Container:
        return ft.Container(
            col={"xs": 12, "sm": 6, "lg": 4, "xl": 3},
            on_click=lambda e, d=d: self._detail(d),
            content=card(
                ft.Column(
                    spacing=Space.S,
                    controls=[
                        ft.Row(
                            [
                                ft.Icon(
                                    ft.Icons.MAP_OUTLINED,
                                    color=Palette.GOLD,
                                ),
                                ft.Text(
                                    d.name,
                                    size=Size.BODY + 1,
                                    weight=ft.FontWeight.W_800,
                                    color=theme.TITLE,
                                    expand=True,
                                ),
                            ]
                        ),
                        muted_text(
                            f"Capital: {d.capital or '—'}",
                            size=Size.NAV,
                        ),
                        ft.Row(
                            wrap=True,
                            spacing=6,
                            run_spacing=6,
                            controls=[
                                chip(
                                    f"{format_number(d.population)} hab.",
                                    "#e8eef7",
                                    Palette.BLUE,
                                ),
                                chip(
                                    f"{format_number(d.surface)} km²",
                                    Palette.GOLD_SOFT,
                                    Palette.GOLD_TEXT,
                                ),
                                chip(
                                    f"{d.municipalities or '—'} municipios",
                                    "#e1f5eb",
                                    "#13764d",
                                ),
                            ],
                        ),
                    ],
                ),
                mobile=self.mobile,
            ),
        )

    def _detail(self, d: Department):
        dialog = ft.AlertDialog(
            title=ft.Text(d.name),
            content=ft.Container(
                width=520,
                content=ft.Column(
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        detail_row("Capital", d.capital),
                        detail_row(
                            "Población",
                            format_number(d.population),
                        ),
                        detail_row(
                            "Superficie",
                            f"{format_number(d.surface)} km²",
                        ),
                        detail_row(
                            "Municipios",
                            d.municipalities,
                        ),
                        ft.Divider(),
                        ft.Text(
                            d.description or "Sin descripción.",
                            size=Size.NAV,
                            color=theme.TEXT,
                        ),
                        muted_text(
                            (
                                "Fuente: API Colombia, a través de "
                                "GET /api/v1/departamentos."
                            ),
                            size=11,
                        ),
                    ],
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

    def _close(self, dialog):
        dialog.open = False
        self.page.update()
