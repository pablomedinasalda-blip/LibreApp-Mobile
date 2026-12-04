"""Pantalla: Préstamos (administrador) / Mis préstamos (lector).

Filtros, búsqueda, ordenación y paginación se aplican en el servidor (GET /loans).
Las reglas de negocio las decide el backend; aquí se muestran sus resultados y
avisos: máximo 3 préstamos activos o vencidos, vencidos, disponibilidad.
"""


import flet as ft

import validators
from models import Book, Loan, LoanEvent
from services.api_client import ApiError
from services.pagination import fetch_all
from ui import theme
from ui.components import StatusBadge, card, confirm_dialog, muted_text, primary_button, text_field
from ui.formatting import days_until, due_label, format_date, format_datetime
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
DATE_FIELDS = [("created_at", "Fecha de solicitud"), ("loan_date", "Fecha de préstamo"), ("due_date", "Fecha de vencimiento"), ("return_date", "Fecha de devolución")]
EVENT_STYLES = {
    "created": ("Solicitud creada", ft.Icons.ADD_CIRCLE_OUTLINE, Palette.BLUE),
    "updated": ("Notas actualizadas", ft.Icons.EDIT_NOTE, Palette.BLUE),
    "approved": ("Aprobado", ft.Icons.CHECK_CIRCLE_OUTLINE, "#16845b"),
    "rejected": ("Rechazado", ft.Icons.CANCEL_OUTLINED, "#475569"),
    "returned": ("Devuelto", ft.Icons.ASSIGNMENT_RETURNED_OUTLINED, "#166534"),
    "overdue": ("Vencido", ft.Icons.WARNING_AMBER_ROUNDED, "#dc4545"),
}


@ft.control
class LoansScreen(Screen):
    def init(self):
        if self.is_admin:
            self.title, self.subtitle = "Gestión de préstamos", "Solicitudes, aprobaciones y devoluciones."
        else:
            self.title, self.subtitle = "Mis préstamos", "Consulta el estado de tus préstamos."
        super().init()

    # ------------------------------------------------------------- filtros

    def build_content(self):
        self._alerts = ft.Column(spacing=Space.S)
        self._search = SearchField(
            hint="Buscar por libro, ISBN, notas" + (" o usuario..." if self.is_admin else "..."), on_search=self._apply
        )
        self._status = select_field("Estado", [("all", "Todos los estados")] + list(LOAN_STATUS_LABELS.items()), "all", on_change=self._apply, width=200)
        self._date_field = select_field("Filtrar fechas por", DATE_FIELDS, "created_at", on_change=self._apply, width=220)
        self._from = DateField(label="Desde", on_change=self._apply)
        self._to = DateField(label="Hasta", on_change=self._apply)
        filters = [self._status]
        if self.is_admin:
            self._category = select_field("Categoría", [("all", "Todas las categorías")], "all", on_change=self._apply, width=220)
            self._user = select_field("Usuario", [("all", "Todos los usuarios")], "all", on_change=self._apply, width=240)
            filters += [self._category, self._user]
        columns = [Column("N.º", "id", numeric=True)]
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
        self._table = DataTableView(columns_spec=columns, fetch=self._fetch, row_cells=self._row, default_sort="created_at")
        actions = [] if self.is_admin else [primary_button("Solicitar préstamo", icon=ft.Icons.ADD, on_click=lambda e: self.page.run_task(self._request))]
        return [
            self._alerts,
            card(
                ft.Column(
                    spacing=Space.M,
                    controls=[
                        self._search,
                        ft.Row(filters, wrap=True, spacing=Space.M, run_spacing=Space.M),
                        ft.Row([self._date_field, self._from, self._to], wrap=True, spacing=Space.M, run_spacing=Space.M),
                    ],
                ),
                mobile=self.mobile,
            ),
            section_header("Historial de préstamos" if self.is_admin else "Mis solicitudes y préstamos", actions=actions),
            self._table,
        ]

    async def load(self):
        await self._load_alerts()
        if self.is_admin:
            try:
                categories = await self.services.categories.list_all()
                users = await self.services.users.list_all()
                self._category.options = [ft.DropdownOption(key="all", text="Todas las categorías")] + [ft.DropdownOption(key=str(c.id), text=c.name) for c in categories]
                self._user.options = [ft.DropdownOption(key="all", text="Todos los usuarios")] + [ft.DropdownOption(key=str(u.id), text=f"{u.name} ({u.email})") for u in users]
                self.update()
            except ApiError:
                pass

    async def _load_alerts(self):
        """Avisos de la regla de negocio a partir de /resumen (datos reales del backend)."""
        try:
            summary = await self.services.dashboard.summary()
        except ApiError:
            return
        alerts = []
        if self.is_admin:
            loans = summary.loans
            if loans.get("pending"):
                alerts.append(alert_banner(f"Hay {loans['pending']} solicitud{'es' if loans['pending'] != 1 else ''} pendiente{'s' if loans['pending'] != 1 else ''} de revisión.", "info"))
            if loans.get("overdue"):
                alerts.append(alert_banner(f"Hay {loans['overdue']} préstamo{'s' if loans['overdue'] != 1 else ''} vencido{'s' if loans['overdue'] != 1 else ''} sin devolver.", "error"))
        else:
            mine = summary.me.get("loans", {})
            in_use = mine.get("active", 0) + mine.get("overdue", 0)
            if in_use >= LOAN_LIMIT:
                alerts.append(alert_banner(f"Alcanzaste el máximo de {LOAN_LIMIT} préstamos activos o vencidos. Devuelve uno para solicitar otro.", "error"))
            else:
                alerts.append(alert_banner(f"Tienes {in_use} de {LOAN_LIMIT} préstamos activos o vencidos.", "info"))
            if mine.get("overdue"):
                alerts.append(alert_banner(f"Tienes {mine['overdue']} préstamo{'s' if mine['overdue'] != 1 else ''} vencido{'s' if mine['overdue'] != 1 else ''}. Devuélvelo{'s' if mine['overdue'] != 1 else ''} lo antes posible.", "error"))
            for item in summary.me.get("upcoming_returns", []):
                days = days_until(item.get("due_date"))
                if item.get("status") == "active" and days is not None and 0 <= days <= 3:
                    alerts.append(alert_banner(f"«{item['book']['title']}» {due_label(item.get('due_date'))}.", "warning"))
            if mine.get("pending"):
                alerts.append(alert_banner(f"Tienes {mine['pending']} solicitud{'es' if mine['pending'] != 1 else ''} pendiente{'s' if mine['pending'] != 1 else ''} de aprobación.", "info"))
        self._alerts.controls = alerts
        self.update()

    async def _apply(self, e=None):
        await self._table.reload(reset_page=True)

    async def _fetch(self, page, sort, direction):
        return await self.services.loans.list(
            page=page,
            sort=sort,
            direction=direction,
            search=search_text(self._search) or None,
            status=None if self._status.value in (None, "all") else self._status.value,
            category_id=dropdown_value(self._category) if self.is_admin else None,
            user_id=dropdown_value(self._user) if self.is_admin else None,
            date_field=self._date_field.value,
            date_from=self._from.value,
            date_to=self._to.value,
        )

    # ------------------------------------------------------------------ filas

    def _row(self, loan: Loan) -> list[ft.Control]:
        due = format_date(loan.due_date)
        if loan.status in ("active", "overdue"):
            due = f"{due}\n{due_label(loan.due_date)}"
        cells = [ft.Text(str(self._table.row_number(loan)), size=Size.SMALL)]
        if self.is_admin:
            cells.append(ft.Text(loan.user.name if loan.user else "—", size=Size.SMALL, weight=ft.FontWeight.W_600))
        cells += [
            ft.Text(loan.book.title if loan.book else "—", weight=ft.FontWeight.W_700, color=theme.TITLE, max_lines=2, width=190),
            ft.Text(loan.book.category.name if loan.book and loan.book.category else "—", size=Size.SMALL),
            StatusBadge(status=loan.status),
            ft.Text(format_date(loan.created_at), size=Size.SMALL),
            ft.Text(format_date(loan.loan_date), size=Size.SMALL),
            ft.Text(due, size=Size.SMALL, color=theme.ERROR if loan.status == "overdue" else None),
            ft.Text(format_date(loan.return_date), size=Size.SMALL),
            ft.Text(loan.notes or "—", size=Size.SMALL, max_lines=2, width=180),
            ft.Row(self._actions(loan), spacing=0),
        ]
        return cells

    def _actions(self, loan: Loan) -> list[ft.Control]:
        actions = [icon_action(ft.Icons.HISTORY, "Ver historial", lambda e, l=loan: self.page.run_task(self._history, l))]
        if self.is_admin:
            if loan.status == "pending":
                actions += [
                    icon_action(ft.Icons.CHECK_CIRCLE_OUTLINE, "Aprobar", lambda e, l=loan: self._process(l, "approve"), color="#16845b"),
                    icon_action(ft.Icons.CANCEL_OUTLINED, "Rechazar", lambda e, l=loan: self._process(l, "reject"), color=Palette.DANGER),
                ]
            if loan.status in ("active", "overdue"):
                actions.append(icon_action(ft.Icons.ASSIGNMENT_RETURNED_OUTLINED, "Registrar devolución", lambda e, l=loan: self._process(l, "return")))
        elif loan.status == "pending":
            actions.append(icon_action(ft.Icons.EDIT_OUTLINED, "Editar notas", lambda e, l=loan: self._edit_notes(l)))
        if loan.status in ("pending", "rejected"):
            actions.append(icon_action(ft.Icons.DELETE_OUTLINE, "Eliminar", lambda e, l=loan: self._confirm_delete(l), color=Palette.DANGER))
        return actions

    async def _refresh(self):
        await self._table.reload()
        await self._load_alerts()

    # ------------------------------------------------------- operaciones

    def _process(self, loan: Loan, action: str):
        title = loan.book.title if loan.book else f"#{loan.id}"
        who = f" de {loan.user.name}" if loan.user else ""
        texts = {
            "approve": ("Aprobar solicitud", f"¿Aprobar el préstamo de «{title}»{who}? Se descontará un ejemplar y la devolución vencerá en 15 días.", "Aprobar", "Préstamo aprobado correctamente."),
            "reject": ("Rechazar solicitud", f"¿Rechazar la solicitud de «{title}»{who}?", "Rechazar", "Solicitud rechazada correctamente."),
            "return": ("Registrar devolución", f"¿Registrar la devolución de «{title}»{who}? El ejemplar volverá a estar disponible.", "Registrar devolución", "Libro devuelto correctamente."),
        }
        dialog_title, message, confirm, success = texts[action]
        operation = {"approve": self.services.loans.approve, "reject": self.services.loans.reject, "return": self.services.loans.return_book}[action]

        async def run():
            try:
                await operation(loan.id)
            except ApiError as error:
                self.notify(error.field_error("loan") or error.field_error("book") or error.message, "error")
                return
            self.notify(success, "success")
            await self._refresh()

        return confirm_dialog(self.page, dialog_title, message, confirm, run, danger=action == "reject")

    def _edit_notes(self, loan: Loan):
        f = {"notes": text_field(label="Notas", value=loan.notes or "", multiline=True, min_lines=3, max_lines=6, max_length=1000)}

        async def save():
            await self.services.loans.update_notes(loan.id, (f["notes"].value or "").strip() or None)
            await self._refresh()
            return "Notas actualizadas."

        form_dialog(
            self.page,
            "Editar notas de la solicitud",
            fields=f,
            controls=[f["notes"], muted_text("Solo se pueden editar solicitudes pendientes.", size=Size.SMALL)],
            on_save=save,
            validate=lambda: {k: v for k, v in {"notes": validators.validate_loan_notes(f["notes"].value)}.items() if v},
        )

    def _confirm_delete(self, loan: Loan):
        async def delete():
            try:
                await self.services.loans.delete(loan.id)
            except ApiError as error:
                self.notify(error.message, "error")
                return
            self.notify("Solicitud eliminada.", "success")
            await self._refresh()

        confirm_dialog(self.page, "Eliminar solicitud", f"¿Eliminar la solicitud #{loan.id}? Solo se pueden eliminar solicitudes pendientes o rechazadas.", "Eliminar", delete, danger=True)

    async def _request(self):
        """Solicitar préstamo eligiendo entre los libros activos con ejemplares."""
        try:
            books: list[Book] = await fetch_all(self.services.books.list, available=True, sort="title", direction="asc")
        except ApiError as error:
            self.notify(error.message, "error")
            return
        if not books:
            self.notify("No hay libros con ejemplares disponibles en este momento.", "warning")
            return
        f = {
            "book_id": select_field("Libro", [(b.id, f"{b.title} — {b.author.name if b.author else ''}") for b in books]),
            "notes": text_field(label="Notas para la biblioteca (opcional)", multiline=True, min_lines=2, max_lines=4, max_length=1000),
        }

        def validate():
            errors = {}
            if not dropdown_value(f["book_id"]):
                errors["book_id"] = "Selecciona un libro."
            notes_error = validators.validate_loan_notes(f["notes"].value)
            if notes_error:
                errors["notes"] = notes_error
            return errors

        async def save():
            try:
                await self.services.loans.create(dropdown_value(f["book_id"]), (f["notes"].value or "").strip() or None)
            except ApiError as error:
                # El límite de 3 préstamos llega en errors.loan: se muestra junto al libro.
                if error.field_error("loan"):
                    error.errors = {"book_id": error.errors["loan"]}
                raise
            await self._refresh()
            return "Solicitud de préstamo enviada correctamente."

        return form_dialog(self.page, "Solicitar préstamo", fields=f, controls=list(f.values()), on_save=save, validate=validate, save_text="Enviar solicitud")

    # ---------------------------------------------------------------- historial

    async def _history(self, loan: Loan):
        try:
            loan, events = await self.services.loans.get(loan.id), await self.services.loans.events(loan.id)
        except ApiError as error:
            self.notify(error.message, "error")
            return
        timeline = [self._event(e) for e in events] or [state_view("empty", "Este préstamo no tiene eventos registrados.")]
        dialog = ft.AlertDialog(
            title=ft.Text(f"Préstamo #{loan.id}"),
            content=ft.Container(
                width=560,
                content=ft.Column(
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                    spacing=Space.M,
                    controls=[
                        ft.Row([StatusBadge(status=loan.status)]),
                        detail_row("Libro", loan.book.title if loan.book else None),
                        detail_row("Usuario", loan.user.name if loan.user else None),
                        detail_row("Solicitado", format_datetime(loan.created_at)),
                        detail_row("Préstamo", format_date(loan.loan_date)),
                        detail_row("Vence", f"{format_date(loan.due_date)} ({due_label(loan.due_date)})" if loan.status in ("active", "overdue") else format_date(loan.due_date)),
                        detail_row("Devuelto", format_date(loan.return_date)),
                        detail_row("Notas", loan.notes),
                        ft.Divider(),
                        ft.Text("Historial de eventos", size=Size.BODY, weight=ft.FontWeight.W_800, color=theme.TITLE),
                        *timeline,
                    ],
                ),
            ),
            actions=[ft.TextButton(content="Cerrar", on_click=lambda e: self._close(dialog))],
        )
        self.page.show_dialog(dialog)

    def _event(self, event: LoanEvent) -> ft.Row:
        label, icon, color = EVENT_STYLES.get(event.type, (event.type, ft.Icons.CIRCLE_OUTLINED, Palette.BLUE))
        who = event.user.name if event.user else "Sistema"
        return ft.Row(
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Icon(icon, color=color, size=22),
                ft.Column(
                    spacing=2,
                    expand=True,
                    controls=[
                        ft.Text(label, weight=ft.FontWeight.W_700, color=theme.TITLE, size=Size.NAV),
                        ft.Text(event.description or "", size=Size.SMALL, color=theme.TEXT),
                        muted_text(f"{format_datetime(event.created_at)} · {who}", size=11),
                    ],
                ),
            ],
        )

    def _close(self, dialog):
        dialog.open = False
        self.page.update()
