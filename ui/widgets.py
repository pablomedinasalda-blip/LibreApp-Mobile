"""Componentes funcionales reutilizables: tablas, filtros, formularios, estados y gráficos.

Complementan a ``ui.components`` (identidad visual) y usan solo sus estilos y
los de ``ui.theme``. Ningún componente hace HTTP: reciben funciones asíncronas
de los servicios.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Awaitable, Callable, Optional

import flet as ft
import flet_charts as fc

from models import PaginatedResult
from services.api_client import ApiError, ValidationError
from ui import theme
from ui.components import card, close_dialog, icon_tile, muted_text, primary_button, secondary_button, text_field
from ui.formatting import format_date, format_number
from ui.theme import Palette, Radius, Size, Space

# Colores de serie para los gráficos, de la paleta de la web.
CHART_COLORS = [Palette.NAVY, Palette.GOLD, Palette.BLUE, "#16845b", "#dc4545", "#8a6fb3", "#4d8fb8", "#b88627"]

# ------------------------------------------------------------------ estados


def state_view(kind: str, message: str = "", on_retry=None) -> ft.Container:
    """Estado de carga ("loading"), vacío ("empty") o error ("error")."""
    if kind == "loading":
        body = [ft.ProgressRing(width=28, height=28, stroke_width=3, color=Palette.GOLD), muted_text(message or "Cargando...", size=Size.NAV)]
    elif kind == "error":
        body = [
            ft.Icon(ft.Icons.ERROR_OUTLINE, size=36, color=theme.ERROR),
            ft.Text(message or "No se pudo cargar la información.", color=theme.ERROR, text_align=ft.TextAlign.CENTER, size=Size.NAV),
            *([secondary_button("Reintentar", icon=ft.Icons.REFRESH, on_click=on_retry)] if on_retry else []),
        ]
    else:
        body = [ft.Icon(ft.Icons.INBOX_OUTLINED, size=36, color=theme.MUTED), muted_text(message or "No hay registros.", size=Size.NAV, text_align=ft.TextAlign.CENTER)]
    return ft.Container(
        padding=Space.XXL,
        alignment=ft.Alignment.CENTER,
        content=ft.Column(body, spacing=Space.M, horizontal_alignment=ft.CrossAxisAlignment.CENTER, tight=True),
    )


def section_header(title: str, subtitle: str = "", actions: Optional[list[ft.Control]] = None) -> ft.Row:
    return ft.Row(
        wrap=True,
        spacing=Space.M,
        run_spacing=Space.S,
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Column(
                spacing=2,
                tight=True,
                controls=[ft.Text(title, size=Size.SECTION, weight=ft.FontWeight.W_800, color=theme.TITLE), *([muted_text(subtitle)] if subtitle else [])],
            ),
            ft.Row(actions or [], spacing=Space.S, wrap=True),
        ],
    )


def detail_row(label: str, value: Any) -> ft.Row:
    return ft.Row(
        vertical_alignment=ft.CrossAxisAlignment.START,
        controls=[
            ft.Container(width=150, content=ft.Text(label, size=Size.SMALL, weight=ft.FontWeight.W_700, color=Palette.BLUE)),
            ft.Text("—" if value in (None, "") else str(value), size=Size.NAV, color=theme.TEXT, expand=True, selectable=True),
        ],
    )


def chip(text: str, background: str, foreground: str) -> ft.Container:
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=11, vertical=5),
        border_radius=Radius.BADGE,
        bgcolor=background,
        content=ft.Text(text, size=11, weight=ft.FontWeight.W_800, color=foreground),
    )


def alert_banner(message: str, kind: str = "warning") -> ft.Container:
    """Aviso de regla de negocio (límite de préstamos, vencidos, disponibilidad)."""
    styles = {
        "warning": ("#fff2d8", "#98670c", ft.Icons.WARNING_AMBER_ROUNDED),
        "error": ("#fde8e8", "#b83232", ft.Icons.ERROR_OUTLINE),
        "success": ("#e1f5eb", "#13764d", ft.Icons.CHECK_CIRCLE_OUTLINE),
        "info": ("#e8eef7", Palette.BLUE, ft.Icons.INFO_OUTLINE),
    }
    background, foreground, icon = styles.get(kind, styles["info"])
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=16, vertical=12),
        border_radius=Radius.BUTTON,
        bgcolor=background,
        content=ft.Row(
            [ft.Icon(icon, color=foreground, size=20), ft.Text(message, color=foreground, size=Size.NAV, weight=ft.FontWeight.W_600, expand=True)],
            vertical_alignment=ft.CrossAxisAlignment.START,
        ),
    )


# ------------------------------------------------------------------ filtros


def select_field(label: str, options: list[tuple[Any, str]], value: Any = None, on_change=None, width: Optional[int] = None, expand=None) -> ft.Dropdown:
    """Dropdown con el estilo de los campos de la web. ``options`` = [(clave, texto)]."""
    return ft.Dropdown(
        label=label,
        value=None if value is None else str(value),
        options=[ft.DropdownOption(key=str(k), text=t) for k, t in options],
        on_select=on_change,
        width=width,
        expand=expand,
        border_radius=Radius.INPUT,
        filled=True,
        border_color=ft.Colors.OUTLINE,
        focused_border_color=Palette.BLUE,
        text_size=Size.NAV,
        enable_filter=len(options) > 8,
        editable=len(options) > 8,
        menu_height=320,
    )


def dropdown_value(control: ft.Dropdown) -> Optional[int]:
    """Valor entero del Dropdown, o None si está vacío o es «todos»."""
    try:
        return int(control.value) if control.value not in (None, "", "all") else None
    except (TypeError, ValueError):
        return None


def SearchField(hint: str = "Buscar...", on_search: Optional[Callable[[str], Awaitable[None]]] = None) -> ft.Row:
    """Campo de búsqueda con botón; Enter también busca. Leer el texto con ``search_text()``.

    Es una Row normal y no un control personalizado: un control derivado de Row
    no recibe el ancho del contenedor y el campo con ``expand`` no se dibuja.
    """
    field_control = text_field(hint_text=hint, prefix_icon=ft.Icons.SEARCH, expand=True)

    async def search(e=None):
        if on_search:
            await on_search(search_text(row))

    field_control.on_submit = search
    row = ft.Row([field_control, primary_button("Buscar", on_click=search)], spacing=Space.S, vertical_alignment=ft.CrossAxisAlignment.CENTER)
    row.search_input = field_control
    return row


def search_text(row: ft.Row) -> str:
    return (row.search_input.value or "").strip()


@ft.control
class DateField(ft.Row):
    """Campo de fecha que se elige con el DatePicker de Flet."""

    label: str = "Fecha"
    value: Optional[date] = field(default=None, metadata={"skip": True})
    on_change: Callable[[Optional[date]], Awaitable[None]] | None = field(default=None, metadata={"skip": True})

    def init(self):
        self.spacing = 0
        self._text = text_field(label=self.label, read_only=True, dense=True, width=170, value=format_date(self.value) if self.value else "")
        self._picker = ft.DatePicker(
            first_date=date(2000, 1, 1),
            last_date=date(2100, 12, 31),
            help_text=self.label,
            confirm_text="Aceptar",
            cancel_text="Cancelar",
            on_change=self._picked,
        )
        self.controls = [
            self._text,
            ft.IconButton(icon=ft.Icons.CALENDAR_MONTH_OUTLINED, icon_color=Palette.BLUE, tooltip=f"Elegir {self.label.lower()}", on_click=self._open),
            ft.IconButton(icon=ft.Icons.CLOSE, icon_size=18, tooltip="Quitar fecha", on_click=self._clear),
        ]

    def _open(self, e):
        self._picker.value = self.value or date.today()
        self.page.show_dialog(self._picker)

    async def _picked(self, e):
        picked = self._picker.value
        self.value = picked.date() if hasattr(picked, "date") else picked
        self._text.value = format_date(self.value)
        self.update()
        if self.on_change:
            await self.on_change(self.value)

    async def _clear(self, e):
        self.value = None
        self._text.value = ""
        self.update()
        if self.on_change:
            await self.on_change(None)


# ------------------------------------------------------------------ tablas


@dataclass
class Column:
    label: str
    sort_key: Optional[str] = None  # campo de ordenación en el servidor
    numeric: bool = False


@ft.control
class DataTableView(ft.Column):
    """DataTable con paginación y ordenación en el servidor y estados de carga/vacío/error.

    ``fetch(page, sort, direction)`` devuelve un PaginatedResult; los filtros los
    captura el propio callable. ``row_cells(item)`` devuelve las celdas de la fila.
    """

    columns_spec: list[Column] | None = field(default=None, metadata={"skip": True})
    fetch: Callable[[int, Optional[str], str], Awaitable[PaginatedResult]] | None = field(default=None, metadata={"skip": True})
    row_cells: Callable[[Any], list[ft.Control]] | None = field(default=None, metadata={"skip": True})
    empty_message: str = "No hay registros que coincidan con la búsqueda."
    default_sort: Optional[str] = None
    default_direction: str = "desc"

    def init(self):
        self.spacing = Space.M
        self.page_number = 1
        self.sort = self.default_sort
        self.direction = self.default_direction
        self.result: Optional[PaginatedResult] = None
        self._body = ft.Container()
        self._pager = ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True)
        self.controls = [self._body, self._pager]

    def did_mount(self):
        self.mounted = True
        self.page.run_task(self.reload)

    def will_unmount(self):
        self.mounted = False

    def update(self):
        # La carga es asíncrona: si el usuario cambió de sección, no se actualiza.
        if getattr(self, "mounted", False):
            super().update()

    def row_number(self, item) -> int:
        """Número consecutivo de la fila en el listado (no el id interno, que en TiDB salta por bloques)."""
        r = self.result
        return (r.current_page - 1) * r.per_page + r.items.index(item) + 1

    async def reload(self, reset_page: bool = False):
        if reset_page:
            self.page_number = 1
        self._body.content = state_view("loading")
        self._pager.visible = False
        self.update()
        try:
            self.result = await self.fetch(self.page_number, self.sort, self.direction)
        except ApiError as error:
            self._body.content = state_view("error", error.message, on_retry=lambda e: self.page.run_task(self.reload))
            self.update()
            return
        if not self.result.items:
            self._body.content = state_view("empty", self.empty_message)
        else:
            self._body.content = self._table()
        self._render_pager()
        self.update()

    def _table(self) -> ft.Control:
        sort_index = next((i for i, c in enumerate(self.columns_spec) if c.sort_key and c.sort_key == self.sort), None)
        table = ft.DataTable(
            columns=[
                ft.DataColumn(
                    label=ft.Text(c.label.upper(), size=11, weight=ft.FontWeight.W_800, color=theme.TITLE),
                    numeric=c.numeric,
                    on_sort=self._sorter(c) if c.sort_key else None,
                )
                for c in self.columns_spec
            ],
            rows=[ft.DataRow(cells=[ft.DataCell(content=cell) for cell in self.row_cells(item)]) for item in self.result.items],
            sort_column_index=sort_index,
            sort_ascending=self.direction == "asc",
            heading_row_color=ft.Colors.with_opacity(0.06, Palette.NAVY),
            column_spacing=22,
            horizontal_lines=ft.BorderSide(width=1, color=theme.BORDER),
            data_row_min_height=52,
        )
        # Desplazamiento horizontal: la tabla nunca desborda en pantallas pequeñas.
        return ft.Container(
            bgcolor=theme.SURFACE,
            border=ft.Border.all(1, theme.BORDER),
            border_radius=Radius.CARD,
            shadow=theme.Shadow.CARD,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            content=ft.Row([table], scroll=ft.ScrollMode.AUTO),
        )

    def _sorter(self, column: Column):
        async def sort(e):
            if self.sort == column.sort_key:
                self.direction = "asc" if self.direction == "desc" else "desc"
            else:
                self.sort, self.direction = column.sort_key, "asc"
            await self.reload(reset_page=True)

        return sort

    def _render_pager(self):
        r = self.result
        self._pager.visible = bool(r and r.total)
        if not r:
            return
        first = (r.current_page - 1) * r.per_page + 1 if r.total else 0
        last = min(r.current_page * r.per_page, r.total)
        self._pager.controls = [
            muted_text(f"Mostrando {first}–{last} de {format_number(r.total)} · página {r.current_page} de {r.last_page}", size=Size.SMALL),
            ft.Row(
                spacing=Space.S,
                controls=[
                    secondary_button("Anterior", icon=ft.Icons.CHEVRON_LEFT, on_click=self._previous, disabled=r.current_page <= 1),
                    secondary_button("Siguiente", icon=ft.Icons.CHEVRON_RIGHT, on_click=self._next, disabled=not r.has_next),
                ],
            ),
        ]

    async def _previous(self, e):
        self.page_number = max(1, self.page_number - 1)
        await self.reload()

    async def _next(self, e):
        self.page_number += 1
        await self.reload()


def icon_action(icon: ft.IconData, tooltip: str, on_click, color: str = Palette.BLUE) -> ft.IconButton:
    return ft.IconButton(icon=icon, icon_color=color, icon_size=20, tooltip=tooltip, on_click=on_click)


# --------------------------------------------------------------- formularios


def apply_errors(fields: dict[str, ft.Control], errors: dict[str, Any]) -> bool:
    """Muestra los errores junto a cada campo (TextField.error / Dropdown.error_text).

    ``errors`` puede venir de la validación local ({campo: texto}) o de un 422
    ({campo: [textos]}). Devuelve True si algún error se asignó a un campo.
    """
    mapped = False
    for name, control in fields.items():
        message = errors.get(name)
        if isinstance(message, list):
            message = message[0] if message else None
        if isinstance(control, ft.Dropdown):
            control.error_text = message
        else:
            control.error = message
        mapped = mapped or bool(message)
    return mapped


def clear_errors(fields: dict[str, ft.Control]) -> None:
    apply_errors(fields, {})


def form_dialog(
    page: ft.Page,
    title: str,
    fields: dict[str, ft.Control],
    controls: list[ft.Control],
    on_save: Callable[[], Awaitable[Optional[str]]],
    validate: Optional[Callable[[], dict[str, str]]] = None,
    save_text: str = "Guardar",
) -> ft.AlertDialog:
    """Formulario en diálogo: valida, confirma con el botón de guardar y muestra errores.

    ``on_save`` hace la petición y devuelve un mensaje de éxito; si lanza
    ValidationError, los errores 422 se colocan junto a cada campo.
    """
    message = ft.Text(visible=False, color=theme.ERROR, size=Size.NAV, weight=ft.FontWeight.W_600)
    progress = ft.ProgressRing(width=18, height=18, stroke_width=2, color=Palette.GOLD, visible=False)

    def close(e=None):
        close_dialog(page, dialog)

    async def save(e):
        message.visible = False
        clear_errors(fields)
        local = validate() if validate else {}
        if local:
            apply_errors(fields, local)
            page.update()
            return
        save_button.disabled = True
        progress.visible = True
        page.update()
        try:
            success = await on_save()
        except ValidationError as error:
            if not apply_errors(fields, error.errors):
                message.value, message.visible = error.message, True
        except ApiError as error:
            message.value, message.visible = error.message, True
        else:
            close()
            if success:
                from ui.components import show_message

                show_message(page, success, "success")
            return
        finally:
            save_button.disabled = False
            progress.visible = False
        page.update()

    save_button = primary_button(save_text, on_click=save)
    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text(title),
        content=ft.Container(
            width=520,
            content=ft.Column([*controls, message], spacing=Space.L, tight=True, scroll=ft.ScrollMode.AUTO),
        ),
        actions=[progress, secondary_button("Cancelar", on_click=close), save_button],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    page.show_dialog(dialog)
    return dialog


# ---------------------------------------------------------------- dashboard


def stat_card(label: str, value: Any, icon: ft.IconData, mobile: bool = False, highlight: Optional[str] = None) -> ft.Container:
    """Tarjeta de estadística del dashboard web (cifra 32 px y barra dorada)."""
    return card(
        ft.Column(
            spacing=Space.M,
            controls=[
                ft.Row([muted_text(label, size=Size.SMALL, weight=ft.FontWeight.W_600, expand=True), icon_tile(icon)]),
                ft.Text(format_number(value), size=Size.STAT - (4 if mobile else 0), weight=ft.FontWeight.W_800, color=highlight or theme.TITLE),
                ft.Container(height=4, border_radius=5, bgcolor=Palette.GOLD),
            ],
        ),
        mobile=mobile,
        col={"xs": 6, "md": 4, "xl": 3},
    )


def _legend(items: list[tuple[str, Any, str]]) -> ft.Column:
    return ft.Column(
        spacing=6,
        controls=[
            ft.Row([ft.Container(width=12, height=12, border_radius=3, bgcolor=color), ft.Text(f"{label}: {format_number(value)}", size=Size.SMALL, color=theme.TEXT)])
            for label, value, color in items
        ],
    )


def bar_chart(items: list[tuple[str, int]], height: int = 220) -> ft.Control:
    """Comparativo en barras. ``items`` = [(etiqueta, valor)]."""
    if not any(v for _, v in items):
        return state_view("empty", "Todavía no hay datos para comparar.")
    max_y = max(v for _, v in items)
    return fc.BarChart(
        height=height,
        expand=True,
        interactive=True,
        max_y=max_y + max(1, round(max_y * 0.15)),
        groups=[
            fc.BarChartGroup(
                x=i,
                rods=[fc.BarChartRod(to_y=v, width=22, color=CHART_COLORS[i % len(CHART_COLORS)], border_radius=4, tooltip=f"{label}: {v}")],
            )
            for i, (label, v) in enumerate(items)
        ],
        bottom_axis=fc.ChartAxis(
            label_size=36,
            labels=[fc.ChartAxisLabel(value=i, label=ft.Text(label, size=10, color=theme.MUTED)) for i, (label, _) in enumerate(items)],
        ),
        left_axis=fc.ChartAxis(label_size=32),
        horizontal_grid_lines=fc.ChartGridLines(color=ft.Colors.with_opacity(0.12, Palette.NAVY), width=1),
    )


def pie_chart(items: list[tuple[str, int]], height: int = 220) -> ft.Control:
    """Distribución en sectores con leyenda. ``items`` = [(etiqueta, valor)]."""
    data = [(label, v, CHART_COLORS[i % len(CHART_COLORS)]) for i, (label, v) in enumerate(items) if v]
    if not data:
        return state_view("empty", "Todavía no hay datos para mostrar la distribución.")
    total = sum(v for _, v, _ in data)
    chart = fc.PieChart(
        height=height,
        width=height,
        center_space_radius=height * 0.18,
        sections_space=2,
        sections=[
            fc.PieChartSection(
                value=v,
                color=color,
                radius=height * 0.3,
                title=f"{round(v * 100 / total)}%",
                title_style=ft.TextStyle(size=11, weight=ft.FontWeight.W_800, color=Palette.WHITE),
            )
            for _, v, color in data
        ],
    )
    return ft.Row([chart, _legend(data)], wrap=True, spacing=Space.XL, vertical_alignment=ft.CrossAxisAlignment.CENTER)


def line_chart(points: list[tuple[str, int]], height: int = 220) -> ft.Control:
    """Tendencia temporal. ``points`` = [(etiqueta del periodo, valor)]."""
    if not points or not any(v for _, v in points):
        return state_view("empty", "Todavía no hay registros en este periodo.")
    max_y = max(v for _, v in points)
    return fc.LineChart(
        height=height,
        expand=True,
        interactive=True,
        min_y=0,
        max_y=max_y + max(1, round(max_y * 0.2)),
        min_x=0,
        max_x=len(points) - 1,
        data_series=[
            fc.LineChartData(
                points=[fc.LineChartDataPoint(x=i, y=v, tooltip=f"{label}: {v}") for i, (label, v) in enumerate(points)],
                color=Palette.BLUE,
                stroke_width=3,
                curved=True,
                prevent_curve_over_shooting=True,
                below_line_bgcolor=ft.Colors.with_opacity(0.12, Palette.BLUE),
            )
        ],
        bottom_axis=fc.ChartAxis(
            label_size=30,
            labels=[fc.ChartAxisLabel(value=i, label=ft.Text(label, size=10, color=theme.MUTED)) for i, (label, _) in enumerate(points)],
        ),
        left_axis=fc.ChartAxis(label_size=32),
        horizontal_grid_lines=fc.ChartGridLines(color=ft.Colors.with_opacity(0.12, Palette.NAVY), width=1),
    )


def chart_card(title: str, chart: ft.Control, subtitle: str = "", mobile: bool = False, col=None) -> ft.Container:
    return card(
        ft.Column(
            spacing=Space.M,
            controls=[
                ft.Text(title, size=Size.BODY + 1, weight=ft.FontWeight.W_800, color=theme.TITLE),
                *([muted_text(subtitle)] if subtitle else []),
                chart,
            ],
        ),
        mobile=mobile,
        col=col or {"xs": 12, "lg": 6},
    )
