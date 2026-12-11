
"""Pantalla: Préstamos (administrador) / Mis préstamos (lector).

Filtros, búsqueda, ordenación y paginación se aplican en el servidor (GET /loans).
Las reglas de negocio las decide el backend.

Modo offline:
- Permite consultar libros previamente guardados en SQLite.
- Guarda solicitudes sin conexión en sync_queue.
- Identifica las solicitudes locales como pendientes de sincronización.
- Guarda las páginas de préstamos consultadas en SQLite.
- Permite consultar páginas previamente guardadas sin conexión.
- Guarda y recupera el detalle y los eventos del historial offline.
"""

import hashlib
import json
from dataclasses import asdict

import flet as ft

import validators
from models import Book, Loan, LoanEvent, PaginatedResult
from services.api_client import (
    ApiError,
    ConnectionFailedError,
    RequestTimeoutError,
)
from services.pagination import fetch_all
from ui import theme
from ui.components import (
    StatusBadge,
    card,
    confirm_dialog,
    muted_text,
    primary_button,
    text_field,
)
from ui.formatting import (
    days_until,
    due_label,
    format_date,
    format_datetime,
)
from ui.screens.base import Screen
from ui.theme import LOAN_STATUS_LABELS, Palette, Size, Space
from ui.widgets import (
    Column,
    DataTableView,
    DateField,
    SearchField,
    search_text,
    alert_banner,
    detail_row,
    dropdown_value,
    form_dialog,
    icon_action,
    section_header,
    select_field,
    state_view,
)

LOAN_LIMIT = 3

DATE_FIELDS = [
    ("created_at", "Fecha de solicitud"),
    ("loan_date", "Fecha de préstamo"),
    ("due_date", "Fecha de vencimiento"),
    ("return_date", "Fecha de devolución"),
]

EVENT_STYLES = {
    "created": (
        "Solicitud creada",
        ft.Icons.ADD_CIRCLE_OUTLINE,
        Palette.BLUE,
    ),
    "updated": (
        "Notas actualizadas",
        ft.Icons.EDIT_NOTE,
        Palette.BLUE,
    ),
    "approved": (
        "Aprobado",
        ft.Icons.CHECK_CIRCLE_OUTLINE,
        "#16845b",
    ),
    "rejected": (
        "Rechazado",
        ft.Icons.CANCEL_OUTLINED,
        "#475569",
    ),
    "returned": (
        "Devuelto",
        ft.Icons.ASSIGNMENT_RETURNED_OUTLINED,
        "#166534",
    ),
    "overdue": (
        "Vencido",
        ft.Icons.WARNING_AMBER_ROUNDED,
        "#dc4545",
    ),
}


@ft.control
class LoansScreen(Screen):

    def init(self):
        if self.is_admin:
            self.title = "Gestión de préstamos"
            self.subtitle = "Solicitudes, aprobaciones y devoluciones."
        else:
            self.title = "Mis préstamos"
            self.subtitle = "Consulta el estado de tus préstamos."

        self._local_queue_alert = None
        self._offline_data_alert = None

        super().init()

    # ------------------------------------------------------------- filtros

    def build_content(self):
        self._alerts = ft.Column(spacing=Space.S)

        self._search = SearchField(
            hint=(
                "Buscar por libro, ISBN, notas"
                + (" o usuario..." if self.is_admin else "...")
            ),
            on_search=self._apply,
        )

        self._status = select_field(
            "Estado",
            [("all", "Todos los estados")]
            + list(LOAN_STATUS_LABELS.items()),
            "all",
            on_change=self._apply,
            width=200,
        )

        self._date_field = select_field(
            "Filtrar fechas por",
            DATE_FIELDS,
            "created_at",
            on_change=self._apply,
            width=220,
        )

        self._from = DateField(
            label="Desde",
            on_change=self._apply,
        )

        self._to = DateField(
            label="Hasta",
            on_change=self._apply,
        )

        filters = [self._status]

        if self.is_admin:
            self._category = select_field(
                "Categoría",
                [("all", "Todas las categorías")],
                "all",
                on_change=self._apply,
                width=220,
            )

            self._user = select_field(
                "Usuario",
                [("all", "Todos los usuarios")],
                "all",
                on_change=self._apply,
                width=240,
            )

            filters += [self._category, self._user]

        columns = [
            Column("N.º", "id", numeric=True),
        ]

        if self.is_admin:
            columns.append(Column("Usuario"))

        columns += [
            Column("Libro"),
            Column("Categoría"),
            Column("Estado", "status"),
            Column("Solicitado", "created_at"),
            Column("Préstamo", "loan_date"),
            Column("Vence", "due_date"),
            Column("Devuelto", "return_date"),
            Column("Notas"),
            Column("Acciones"),
        ]

        self._table = DataTableView(
            columns_spec=columns,
            fetch=self._fetch,
            row_cells=self._row,
            default_sort="created_at",
        )

        actions = [
            primary_button(
                "Exportar Excel",
                icon=ft.Icons.DOWNLOAD,
                on_click=lambda e: self.page.run_task(
                    self._download_report,
                    "excel",
                ),
            ),
            primary_button(
                "Exportar PDF",
                icon=ft.Icons.DOWNLOAD,
                on_click=lambda e: self.page.run_task(
                    self._download_report,
                    "pdf",
                ),
            ),
        ]

        if not self.is_admin:
            actions.append(
                primary_button(
                    "Solicitar préstamo",
                    icon=ft.Icons.ADD,
                    on_click=lambda e: self.page.run_task(
                        self._request
                    ),
                )
            )
        return [
            self._alerts,
            card(
                ft.Column(
                    spacing=Space.M,
                    controls=[
                        self._search,
                        ft.Row(
                            filters,
                            wrap=True,
                            spacing=Space.M,
                            run_spacing=Space.M,
                        ),
                        ft.Row(
                            [
                                self._date_field,
                                self._from,
                                self._to,
                            ],
                            wrap=True,
                            spacing=Space.M,
                            run_spacing=Space.M,
                        ),
                    ],
                ),
                mobile=self.mobile,
            ),
            section_header(
                (
                    "Historial de préstamos"
                    if self.is_admin
                    else "Mis solicitudes y préstamos"
                ),
                actions=actions,
            ),
            self._table,
        ]

    async def load(self):
        await self._load_alerts()

        if self.is_admin:
            try:
                categories = await self.services.categories.list_all()
                users = await self.services.users.list_all()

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
                    for category in categories
                ]

                self._user.options = [
                    ft.DropdownOption(
                        key="all",
                        text="Todos los usuarios",
                    )
                ] + [
                    ft.DropdownOption(
                        key=str(user.id),
                        text=f"{user.name} ({user.email})",
                    )
                    for user in users
                ]

                self.update()

            except ApiError:
                pass

    async def _load_alerts(self):
        """Avisos basados en los datos reales del backend."""

        try:
            summary = await self.services.dashboard.summary()

        except ApiError:
            await self._refresh_local_queue_alert()
            return

        alerts = []

        if self.is_admin:
            loans = summary.loans

            if loans.get("pending"):
                alerts.append(
                    alert_banner(
                        (
                            f"Hay {loans['pending']} solicitud"
                            f"{'es' if loans['pending'] != 1 else ''} "
                            f"pendiente"
                            f"{'s' if loans['pending'] != 1 else ''} "
                            "de revisión."
                        ),
                        "info",
                    )
                )

            if loans.get("overdue"):
                alerts.append(
                    alert_banner(
                        (
                            f"Hay {loans['overdue']} préstamo"
                            f"{'s' if loans['overdue'] != 1 else ''} "
                            f"vencido"
                            f"{'s' if loans['overdue'] != 1 else ''} "
                            "sin devolver."
                        ),
                        "error",
                    )
                )

        else:
            mine = summary.me.get("loans", {})

            in_use = (
                mine.get("active", 0)
                + mine.get("overdue", 0)
            )

            if in_use >= LOAN_LIMIT:
                alerts.append(
                    alert_banner(
                        (
                            f"Alcanzaste el máximo de {LOAN_LIMIT} "
                            "préstamos activos o vencidos. "
                            "Devuelve uno para solicitar otro."
                        ),
                        "error",
                    )
                )
            else:
                alerts.append(
                    alert_banner(
                        (
                            f"Tienes {in_use} de {LOAN_LIMIT} "
                            "préstamos activos o vencidos."
                        ),
                        "info",
                    )
                )

            if mine.get("overdue"):
                alerts.append(
                    alert_banner(
                        (
                            f"Tienes {mine['overdue']} préstamo"
                            f"{'s' if mine['overdue'] != 1 else ''} "
                            "vencido"
                            f"{'s' if mine['overdue'] != 1 else ''}. "
                            "Devuélvelo lo antes posible."
                        ),
                        "error",
                    )
                )

            for item in summary.me.get("upcoming_returns", []):
                days = days_until(item.get("due_date"))

                if (
                    item.get("status") == "active"
                    and days is not None
                    and 0 <= days <= 3
                ):
                    alerts.append(
                        alert_banner(
                            (
                                f"«{item['book']['title']}» "
                                f"{due_label(item.get('due_date'))}."
                            ),
                            "warning",
                        )
                    )

            if mine.get("pending"):
                alerts.append(
                    alert_banner(
                        (
                            f"Tienes {mine['pending']} solicitud"
                            f"{'es' if mine['pending'] != 1 else ''} "
                            f"pendiente"
                            f"{'s' if mine['pending'] != 1 else ''} "
                            "de aprobación."
                        ),
                        "info",
                    )
                )

        self._alerts.controls = alerts

        await self._refresh_local_queue_alert()
        self.update()

    async def _refresh_local_queue_alert(self):
        """Muestra cuántas solicitudes locales esperan sincronización."""

        if self.is_admin or self.local_db is None:
            return

        if self._local_queue_alert is not None:
            self._alerts.controls = [
                control
                for control in self._alerts.controls
                if control is not self._local_queue_alert
            ]

            self._local_queue_alert = None

        try:
            pending = self.local_db.get_pending_operations(
                self.user.id
            )

            count = sum(
                1
                for item in pending
                if item.get("operation") == "loans.create"
            )

        except Exception as error:
            print(
                "[OFFLINE] No se pudo consultar la cola local:",
                error,
            )
            return

        if count:
            self._local_queue_alert = alert_banner(
                (
                    f"Tienes {count} solicitud"
                    f"{'es' if count != 1 else ''} guardada"
                    f"{'s' if count != 1 else ''} en este dispositivo "
                    "pendiente"
                    f"{'s' if count != 1 else ''} de sincronización. "
                    "Todavía no "
                    f"{'han sido enviadas' if count != 1 else 'ha sido enviada'} "
                    "a la biblioteca."
                ),
                "warning",
            )

            self._alerts.controls.append(
                self._local_queue_alert
            )

    # --------------------------------------------------------- caché offline

    def _cache_resource(self, resource: str) -> str:
        """Construye un recurso de caché aislado por usuario."""

        return resource

    def _save_cache_record(
        self,
        resource: str,
        record: dict,
    ) -> None:
        """Guarda un registro en SQLite sin interrumpir la pantalla."""

        if self.local_db is None:
            return

        try:
            self.local_db.save_records(
                self.user.id,
                self._cache_resource(resource),
                [record],
            )

        except Exception as error:
            print(
                f"[OFFLINE] No se pudo guardar {resource}:",
                error,
            )

    def _get_cache_record(
        self,
        resource: str,
        record_id: str,
    ):
        """Recupera un registro específico de la caché."""

        if self.local_db is None:
            return None

        try:
            records = self.local_db.get_records(
                self.user.id,
                self._cache_resource(resource),
            )

            return next(
                (
                    record
                    for record in records
                    if str(record.get("id")) == str(record_id)
                ),
                None,
            )

        except Exception as error:
            print(
                f"[OFFLINE] No se pudo recuperar {resource}:",
                error,
            )
            return None

    def _set_offline_data_alert(self, visible: bool):
        """Muestra o retira el aviso de datos recuperados desde SQLite."""

        if self._offline_data_alert is not None:
            self._alerts.controls = [
                control
                for control in self._alerts.controls
                if control is not self._offline_data_alert
            ]

            self._offline_data_alert = None

        if visible:
            self._offline_data_alert = alert_banner(
                (
                    "Sin conexión: estás consultando información "
                    "guardada anteriormente en este dispositivo. "
                    "Los datos pueden estar desactualizados."
                ),
                "warning",
            )

            self._alerts.controls.insert(
                0,
                self._offline_data_alert,
            )

        self.update()

    def _loan_page_resource(self, filters: dict) -> str:
        """Genera una clave estable para cada combinación de filtros."""

        encoded = json.dumps(
            filters,
            sort_keys=True,
            ensure_ascii=False,
            default=str,
        )

        digest = hashlib.sha256(
            encoded.encode("utf-8")
        ).hexdigest()

        return f"loans_page:{digest}"



    # ------------------------------------------------------- reportes Excel/PDF

    def _report_filters(self) -> dict:
        """Obtiene los filtros actuales para exportar los pr?stamos."""

        date_from = self._from.value
        date_to = self._to.value

        def date_value(value):
            if value is None or value == "":
                return None
            return (
                value.isoformat()
                if hasattr(value, "isoformat")
                else str(value)
            )

        filters = {
            "search": search_text(self._search) or None,
            "status": (
                None
                if self._status.value in (None, "", "all")
                else self._status.value
            ),
            "date_field": (
                self._date_field.value
                if date_from or date_to
                else None
            ),
            "date_from": date_value(date_from),
            "date_to": date_value(date_to),
        }

        if self.is_admin:
            filters["category_id"] = dropdown_value(self._category)
            filters["user_id"] = dropdown_value(self._user)

        return {
            key: value
            for key, value in filters.items()
            if value not in (None, "", "all")
        }

    async def _download_report(self, report_format: str):
        """Descarga un reporte autenticado y permite guardar el archivo."""

        if report_format not in ("excel", "pdf"):
            self.notify("Formato de reporte no v?lido.", "error")
            return

        try:
            filters = self._report_filters()

            if report_format == "excel":
                content, filename = (
                    await self.services.loans.download_excel(filters)
                )
                title = "Guardar reporte Excel"
                extension = "xlsx"
            else:
                content, filename = (
                    await self.services.loans.download_pdf(filters)
                )
                title = "Guardar reporte PDF"
                extension = "pdf"

            if not content:
                self.notify(
                    "El servidor no gener? un archivo v?lido.",
                    "error",
                )
                return

            if not filename.lower().endswith(f".{extension}"):
                filename = f"reporte_prestamos.{extension}"

            picker = ft.FilePicker()

            saved_path = await picker.save_file(
                dialog_title=title,
                file_name=filename,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=[extension],
                src_bytes=content,
            )

            if saved_path:
                self.notify(
                    f"Reporte guardado correctamente: {saved_path}",
                    "success",
                )

        except (ConnectionFailedError, RequestTimeoutError) as error:
            self.notify(
                "No fue posible generar el reporte. Necesitas conexi?n con el servidor.",
                "warning",
            )
            print("[REPORTES] Error de conexi?n:", error.message)

        except ApiError as error:
            self.notify(error.message, "error")
            print("[REPORTES] Error de API:", error.message)

        except Exception as error:
            print("[REPORTES] Error al guardar el archivo:", error)
            self.notify(
                "No fue posible descargar o guardar el reporte.",
                "error",
            )

    async def _apply(self, e=None):
        await self._table.reload(reset_page=True)

    async def _fetch(self, page, sort, direction):
        """Consulta préstamos en API y utiliza SQLite si falla la conexión."""

        filters = {
            "page": page,
            "sort": sort,
            "direction": direction,
            "search": search_text(self._search) or None,
            "status": (
                None
                if self._status.value in (None, "all")
                else self._status.value
            ),
            "category_id": (
                dropdown_value(self._category)
                if self.is_admin
                else None
            ),
            "user_id": (
                dropdown_value(self._user)
                if self.is_admin
                else None
            ),
            "date_field": self._date_field.value,
            "date_from": self._from.value,
            "date_to": self._to.value,
        }

        resource = self._loan_page_resource(filters)

        try:
            result = await self.services.loans.list(
                page=page,
                sort=sort,
                direction=direction,
                search=filters["search"],
                status=filters["status"],
                category_id=filters["category_id"],
                user_id=filters["user_id"],
                date_field=filters["date_field"],
                date_from=filters["date_from"],
                date_to=filters["date_to"],
            )

            self._save_cache_record(
                resource,
                {
                    "id": "page",
                    "items": [
                        asdict(loan)
                        for loan in result.items
                    ],
                    "current_page": result.current_page,
                    "last_page": result.last_page,
                    "per_page": result.per_page,
                    "total": result.total,
                    "extra": result.extra,
                },
            )

            self._set_offline_data_alert(False)

            return result

        except (
            ConnectionFailedError,
            RequestTimeoutError,
        ) as error:
            print(
                "[OFFLINE] No se pudo consultar el historial:",
                error.message,
            )

            cached = self._get_cache_record(
                resource,
                "page",
            )

            if cached is None:
                raise

            try:
                items = [
                    Loan.from_json(item)
                    for item in cached.get("items", [])
                ]

                result = PaginatedResult(
                    items=items,
                    current_page=cached.get("current_page", 1),
                    last_page=cached.get("last_page", 1),
                    per_page=cached.get("per_page", 15),
                    total=cached.get("total", len(items)),
                    extra=cached.get("extra", {}),
                )

            except (KeyError, TypeError, ValueError) as cache_error:
                print(
                    "[OFFLINE] La página guardada no es válida:",
                    cache_error,
                )
                raise

            self._set_offline_data_alert(True)

            return result

    # ------------------------------------------------------------------ filas

    def _row(self, loan: Loan) -> list[ft.Control]:
        due = format_date(loan.due_date)

        if loan.status in ("active", "overdue"):
            due = f"{due}\n{due_label(loan.due_date)}"

        cells = [
            ft.Text(
                str(self._table.row_number(loan)),
                size=Size.SMALL,
            )
        ]

        if self.is_admin:
            cells.append(
                ft.Text(
                    loan.user.name if loan.user else "—",
                    size=Size.SMALL,
                    weight=ft.FontWeight.W_600,
                )
            )

        cells += [
            ft.Text(
                loan.book.title if loan.book else "—",
                weight=ft.FontWeight.W_700,
                color=theme.TITLE,
                max_lines=2,
                width=190,
            ),
            ft.Text(
                (
                    loan.book.category.name
                    if loan.book and loan.book.category
                    else "—"
                ),
                size=Size.SMALL,
            ),
            StatusBadge(status=loan.status),
            ft.Text(
                format_date(loan.created_at),
                size=Size.SMALL,
            ),
            ft.Text(
                format_date(loan.loan_date),
                size=Size.SMALL,
            ),
            ft.Text(
                due,
                size=Size.SMALL,
                color=(
                    theme.ERROR
                    if loan.status == "overdue"
                    else None
                ),
            ),
            ft.Text(
                format_date(loan.return_date),
                size=Size.SMALL,
            ),
            ft.Text(
                loan.notes or "—",
                size=Size.SMALL,
                max_lines=2,
                width=180,
            ),
            ft.Row(
                self._actions(loan),
                spacing=0,
            ),
        ]

        return cells

    def _actions(self, loan: Loan) -> list[ft.Control]:
        actions = [
            icon_action(
                ft.Icons.HISTORY,
                "Ver historial",
                lambda e, l=loan: self.page.run_task(
                    self._history,
                    l,
                ),
            )
        ]

        if self.is_admin:
            if loan.status == "pending":
                actions += [
                    icon_action(
                        ft.Icons.CHECK_CIRCLE_OUTLINE,
                        "Aprobar",
                        lambda e, l=loan: self._process(
                            l,
                            "approve",
                        ),
                        color="#16845b",
                    ),
                    icon_action(
                        ft.Icons.CANCEL_OUTLINED,
                        "Rechazar",
                        lambda e, l=loan: self._process(
                            l,
                            "reject",
                        ),
                        color=Palette.DANGER,
                    ),
                ]

            if loan.status in ("active", "overdue"):
                actions.append(
                    icon_action(
                        ft.Icons.ASSIGNMENT_RETURNED_OUTLINED,
                        "Registrar devolución",
                        lambda e, l=loan: self._process(
                            l,
                            "return",
                        ),
                    )
                )

        elif loan.status == "pending":
            actions.append(
                icon_action(
                    ft.Icons.EDIT_OUTLINED,
                    "Editar notas",
                    lambda e, l=loan: self._edit_notes(l),
                )
            )

        if loan.status in ("pending", "rejected"):
            actions.append(
                icon_action(
                    ft.Icons.DELETE_OUTLINE,
                    "Eliminar",
                    lambda e, l=loan: self._confirm_delete(l),
                    color=Palette.DANGER,
                )
            )

        return actions

    async def _refresh(self):
        await self._table.reload()
        await self._load_alerts()

    # ------------------------------------------------------- operaciones

    def _process(self, loan: Loan, action: str):
        title = (
            loan.book.title
            if loan.book
            else f"#{loan.id}"
        )

        who = (
            f" de {loan.user.name}"
            if loan.user
            else ""
        )

        texts = {
            "approve": (
                "Aprobar solicitud",
                (
                    f"¿Aprobar el préstamo de «{title}»{who}? "
                    "Se descontará un ejemplar y la devolución "
                    "vencerá en 15 días."
                ),
                "Aprobar",
                "Préstamo aprobado correctamente.",
            ),
            "reject": (
                "Rechazar solicitud",
                f"¿Rechazar la solicitud de «{title}»{who}?",
                "Rechazar",
                "Solicitud rechazada correctamente.",
            ),
            "return": (
                "Registrar devolución",
                (
                    f"¿Registrar la devolución de «{title}»{who}? "
                    "El ejemplar volverá a estar disponible."
                ),
                "Registrar devolución",
                "Libro devuelto correctamente.",
            ),
        }

        (
            dialog_title,
            message,
            confirm,
            success,
        ) = texts[action]

        operation = {
            "approve": self.services.loans.approve,
            "reject": self.services.loans.reject,
            "return": self.services.loans.return_book,
        }[action]

        async def run():
            try:
                await operation(loan.id)

            except ApiError as error:
                self.notify(
                    (
                        error.field_error("loan")
                        or error.field_error("book")
                        or error.message
                    ),
                    "error",
                )
                return

            self.notify(success, "success")
            await self._refresh()

        return confirm_dialog(
            self.page,
            dialog_title,
            message,
            confirm,
            run,
            danger=action == "reject",
        )

    def _edit_notes(self, loan: Loan):
        f = {
            "notes": text_field(
                label="Notas",
                value=loan.notes or "",
                multiline=True,
                min_lines=3,
                max_lines=6,
                max_length=1000,
            )
        }

        async def save():
            await self.services.loans.update_notes(
                loan.id,
                (f["notes"].value or "").strip() or None,
            )

            await self._refresh()
            return "Notas actualizadas."

        form_dialog(
            self.page,
            "Editar notas de la solicitud",
            fields=f,
            controls=[
                f["notes"],
                muted_text(
                    "Solo se pueden editar solicitudes pendientes.",
                    size=Size.SMALL,
                ),
            ],
            on_save=save,
            validate=lambda: {
                key: value
                for key, value in {
                    "notes": validators.validate_loan_notes(
                        f["notes"].value
                    )
                }.items()
                if value
            },
        )

    def _confirm_delete(self, loan: Loan):
        async def delete():
            try:
                await self.services.loans.delete(loan.id)

            except ApiError as error:
                self.notify(error.message, "error")
                return

            self.notify(
                "Solicitud eliminada.",
                "success",
            )

            await self._refresh()

        confirm_dialog(
            self.page,
            "Eliminar solicitud",
            (
                f"¿Eliminar la solicitud #{loan.id}? "
                "Solo se pueden eliminar solicitudes pendientes "
                "o rechazadas."
            ),
            "Eliminar",
            delete,
            danger=True,
        )

    # ------------------------------------------------------- modo offline

    def _get_cached_books(self) -> list[Book]:
        """Recupera libros previamente almacenados en SQLite."""

        if self.local_db is None:
            return []

        records = self.local_db.get_records_by_prefix(
            self.user.id,
            "books_catalog:",
        )

        books_by_id = {}

        for record in records:
            try:
                book = Book.from_json(record)

                if (
                    book.active
                    and book.copies_available > 0
                ):
                    books_by_id[book.id] = book

            except (KeyError, TypeError, ValueError) as error:
                print(
                    "[OFFLINE] Registro de libro no válido:",
                    error,
                )

        return sorted(
            books_by_id.values(),
            key=lambda book: book.title.casefold(),
        )

    async def _request(self):
        """Solicita un préstamo online o lo guarda localmente."""

        offline = False

        try:
            books: list[Book] = await fetch_all(
                self.services.books.list,
                available=True,
                sort="title",
                direction="asc",
            )

        except (
            ConnectionFailedError,
            RequestTimeoutError,
        ) as error:
            print(
                "[OFFLINE] No fue posible consultar el catálogo:",
                error.message,
            )

            offline = True
            books = self._get_cached_books()

        except ApiError as error:
            self.notify(
                error.message,
                "error",
            )
            return

        if not books:
            if offline:
                self.notify(
                    (
                        "No hay libros disponibles guardados en este "
                        "dispositivo. Conéctate a Internet y consulta "
                        "el catálogo para guardarlos."
                    ),
                    "warning",
                )
            else:
                self.notify(
                    (
                        "No hay libros con ejemplares disponibles "
                        "en este momento."
                    ),
                    "warning",
                )

            return

        fields = {
            "book_id": select_field(
                "Libro",
                [
                    (
                        book.id,
                        (
                            f"{book.title} — "
                            f"{book.author.name if book.author else ''}"
                        ),
                    )
                    for book in books
                ],
            ),
            "notes": text_field(
                label="Notas para la biblioteca (opcional)",
                multiline=True,
                min_lines=2,
                max_lines=4,
                max_length=1000,
            ),
        }

        def validate():
            errors = {}

            if not dropdown_value(fields["book_id"]):
                errors["book_id"] = "Selecciona un libro."

            notes_error = validators.validate_loan_notes(
                fields["notes"].value
            )

            if notes_error:
                errors["notes"] = notes_error

            return errors

        async def save():
            book_id = dropdown_value(fields["book_id"])
            notes = (
                (fields["notes"].value or "").strip()
                or None
            )

            if not book_id:
                raise ValueError(
                    "Debes seleccionar un libro."
                )

            if offline:
                return self._enqueue_loan_request(
                    book_id,
                    notes,
                )

            try:
                await self.services.loans.create(
                    int(book_id),
                    notes,
                )

            except ConnectionFailedError:
                return self._enqueue_loan_request(
                    book_id,
                    notes,
                )

            except RequestTimeoutError:
                self.notify(
                    (
                        "La conexión agotó el tiempo de espera. "
                        "No podemos confirmar si el servidor recibió "
                        "la solicitud. Revisa tus préstamos antes "
                        "de volver a enviarla."
                    ),
                    "warning",
                )
                return None

            except ApiError as error:
                if error.field_error("loan"):
                    error.errors = {
                        "book_id": error.errors["loan"]
                    }

                raise

            await self._refresh()

            return "Solicitud de préstamo enviada correctamente."

        controls = list(fields.values())

        if offline:
            controls.append(
                muted_text(
                    (
                        "Estás sin conexión. Los libros mostrados "
                        "provienen de la última información guardada "
                        "en este dispositivo. La disponibilidad puede "
                        "haber cambiado. La solicitud quedará pendiente "
                        "y el servidor validará las reglas cuando se "
                        "sincronice."
                    ),
                    size=Size.SMALL,
                )
            )

        return form_dialog(
            self.page,
            "Solicitar préstamo",
            fields=fields,
            controls=controls,
            on_save=save,
            validate=validate,
            save_text=(
                "Guardar solicitud pendiente"
                if offline
                else "Enviar solicitud"
            ),
        )

    def _enqueue_loan_request(
        self,
        book_id,
        notes,
    ) -> str:
        """Guarda una solicitud local para sincronizarla después."""

        if self.local_db is None:
            raise RuntimeError(
                "La base de datos local no está disponible."
            )

        operation_id = self.local_db.enqueue(
            self.user.id,
            "loans.create",
            {
                "book_id": int(book_id),
                "notes": notes,
            },
        )

        print(
            "[OFFLINE] Solicitud de préstamo guardada:",
            operation_id,
        )

        self.page.run_task(
            self._refresh_local_queue_alert
        )

        self.notify(
            (
                "Solicitud guardada en este dispositivo. "
                "Está pendiente de sincronización y todavía "
                "no ha sido recibida ni aprobada por la biblioteca."
            ),
            "warning",
        )

        return (
            "Solicitud guardada localmente. "
            "Quedó pendiente de sincronización."
        )

    # ---------------------------------------------------------------- historial

    async def _history(self, loan: Loan):
        """Consulta historial online y utiliza el historial guardado offline."""

        resource_detail = f"loan_detail:{loan.id}"
        resource_events = f"loan_events:{loan.id}"

        try:
            fresh_loan = await self.services.loans.get(loan.id)

            self._save_cache_record(
                resource_detail,
                {
                    "id": str(loan.id),
                    "data": asdict(fresh_loan),
                },
            )

            events = await self.services.loans.events(loan.id)

            self._save_cache_record(
                resource_events,
                {
                    "id": str(loan.id),
                    "items": [
                        asdict(event)
                        for event in events
                    ],
                },
            )

            loan = fresh_loan
            self._set_offline_data_alert(False)

        except (
            ConnectionFailedError,
            RequestTimeoutError,
        ) as error:
            print(
                "[OFFLINE] No se pudo consultar el historial:",
                error.message,
            )

            cached_loan = self._get_cache_record(
                resource_detail,
                str(loan.id),
            )

            cached_events = self._get_cache_record(
                resource_events,
                str(loan.id),
            )

            if cached_loan is None:
                self.notify(
                    (
                        "No hay conexión y todavía no existe un "
                        "detalle guardado de este préstamo. "
                        "Consulta su historial cuando vuelva Internet."
                    ),
                    "warning",
                )
                return

            try:
                loan = Loan.from_json(
                    cached_loan["data"]
                )

                events = (
                    [
                        LoanEvent.from_json(item)
                        for item in cached_events.get("items", [])
                    ]
                    if cached_events is not None
                    else []
                )

            except (KeyError, TypeError, ValueError) as cache_error:
                print(
                    "[OFFLINE] El historial guardado no es válido:",
                    cache_error,
                )

                self.notify(
                    "No fue posible recuperar el historial guardado.",
                    "error",
                )
                return

            self._set_offline_data_alert(True)

        except ApiError as error:
            self.notify(
                error.message,
                "error",
            )
            return

        timeline = (
            [self._event(event) for event in events]
            or [
                state_view(
                    "empty",
                    (
                        "No hay eventos guardados para este préstamo."
                        if self.local_db is not None
                        else "Este préstamo no tiene eventos registrados."
                    ),
                )
            ]
        )

        if (
            self._offline_data_alert is not None
            and not events
        ):
            timeline.append(
                muted_text(
                    (
                        "El historial de eventos no estaba guardado "
                        "anteriormente en este dispositivo."
                    ),
                    size=Size.SMALL,
                )
            )

        dialog = ft.AlertDialog(
            title=ft.Text(f"Préstamo #{loan.id}"),
            content=ft.Container(
                width=560,
                content=ft.Column(
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                    spacing=Space.M,
                    controls=[
                        ft.Row(
                            [StatusBadge(status=loan.status)]
                        ),
                        detail_row(
                            "Libro",
                            loan.book.title if loan.book else None,
                        ),
                        detail_row(
                            "Usuario",
                            loan.user.name if loan.user else None,
                        ),
                        detail_row(
                            "Solicitado",
                            format_datetime(loan.created_at),
                        ),
                        detail_row(
                            "Préstamo",
                            format_date(loan.loan_date),
                        ),
                        detail_row(
                            "Vence",
                            (
                                f"{format_date(loan.due_date)} "
                                f"({due_label(loan.due_date)})"
                                if loan.status in ("active", "overdue")
                                else format_date(loan.due_date)
                            ),
                        ),
                        detail_row(
                            "Devuelto",
                            format_date(loan.return_date),
                        ),
                        detail_row(
                            "Notas",
                            loan.notes,
                        ),
                        ft.Divider(),
                        ft.Text(
                            "Historial de eventos",
                            size=Size.BODY,
                            weight=ft.FontWeight.W_800,
                            color=theme.TITLE,
                        ),
                        *timeline,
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

    def _event(self, event: LoanEvent) -> ft.Row:
        label, icon, color = EVENT_STYLES.get(
            event.type,
            (
                event.type,
                ft.Icons.CIRCLE_OUTLINED,
                Palette.BLUE,
            ),
        )

        who = (
            event.user.name
            if event.user
            else "Sistema"
        )

        return ft.Row(
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Icon(
                    icon,
                    color=color,
                    size=22,
                ),
                ft.Column(
                    spacing=2,
                    expand=True,
                    controls=[
                        ft.Text(
                            label,
                            weight=ft.FontWeight.W_700,
                            color=theme.TITLE,
                            size=Size.NAV,
                        ),
                        ft.Text(
                            event.description or "",
                            size=Size.SMALL,
                            color=theme.TEXT,
                        ),
                        muted_text(
                            (
                                f"{format_datetime(event.created_at)} "
                                f"· {who}"
                            ),
                            size=11,
                        ),
                    ],
                ),
            ],
        )

    def _close(self, dialog):
        dialog.open = False
        self.page.update()
