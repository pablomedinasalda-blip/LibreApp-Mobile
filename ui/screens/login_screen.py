"""Pantalla: inicio de sesión contra POST /login."""

from dataclasses import field
from typing import Awaitable, Callable

import flet as ft

import config
import validators
from models import User
from services import Services
from services.api_client import (
    ApiError,
    ConnectionFailedError,
    RequestTimeoutError,
    TooManyRequestsError,
    ValidationError,
)
from ui import theme
from ui.components import LoadingIndicator

EMAIL_MAX_LENGTH = 255


@ft.control
class LoginScreen(ft.Column):
    # Estado solo de Python: no se serializa hacia el cliente Flet.
    services: Services | None = field(default=None, metadata={"skip": True})
    on_success: Callable[[str, User], Awaitable[None]] | None = field(default=None, metadata={"skip": True})
    notice: str = ""

    def init(self):
        self.spacing = 16
        self.scroll = ft.ScrollMode.AUTO
        self.expand = True
        self.horizontal_alignment = ft.CrossAxisAlignment.CENTER

        self._email = ft.TextField(
            label="Correo electrónico",
            prefix_icon=ft.Icons.EMAIL_OUTLINED,
            keyboard_type=ft.KeyboardType.EMAIL,
            autofill_hints=[ft.AutofillHint.EMAIL],
            max_length=EMAIL_MAX_LENGTH,
            autofocus=True,
            on_change=self._clear_field_error,
            on_submit=self._focus_password,
        )
        self._password = ft.TextField(
            label="Contraseña",
            prefix_icon=ft.Icons.LOCK_OUTLINE,
            password=True,
            can_reveal_password=True,
            autofill_hints=[ft.AutofillHint.PASSWORD],
            on_change=self._clear_field_error,
            on_submit=self._submit,
        )
        self._message = ft.Text(visible=False)
        self._submit_button = ft.FilledButton(content="Ingresar", icon=ft.Icons.LOGIN, on_click=self._submit, expand=True)
        self._loading = LoadingIndicator(message="Iniciando sesión...", visible=False)

        if self.notice:
            self._show_message(self.notice, theme.WARNING)

        form = ft.Column(
            spacing=16,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                ft.Icon(ft.Icons.LOCAL_LIBRARY_OUTLINED, size=56),
                ft.Text("Iniciar sesión", size=24, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
                ft.Text("Usa la misma cuenta de la biblioteca web.", size=13, text_align=ft.TextAlign.CENTER),
                self._email,
                self._password,
                self._message,
                ft.Row([self._submit_button]),
                self._loading,
                ft.TextButton(
                    content="Probar conexión con el servidor",
                    icon=ft.Icons.WIFI_TETHERING,
                    on_click=self._check_connection,
                ),
                ft.Text(f"Servidor: {config.API_BASE_URL}", size=11, selectable=True, text_align=ft.TextAlign.CENTER),
            ],
        )
        # Ancho completo en móvil y una columna centrada en pantallas grandes.
        self.controls = [
            ft.ResponsiveRow(
                alignment=ft.MainAxisAlignment.CENTER,
                controls=[ft.Container(col={"xs": 12, "sm": 8, "md": 6, "lg": 4}, padding=ft.Padding.only(top=24), content=form)],
            )
        ]

    # ---- validación ---------------------------------------------------

    def _validate(self) -> bool:
        email = (self._email.value or "").strip()
        password = self._password.value or ""
        self._email.error = validators.first_error(
            validators.required(email, "El correo"),
            validators.email(email),
            validators.max_length(email, EMAIL_MAX_LENGTH, "El correo"),
        )
        self._password.error = validators.required(password, "La contraseña")
        return not (self._email.error or self._password.error)

    def _clear_field_error(self, e: ft.Event[ft.TextField]):
        if e.control.error:
            e.control.error = None
            e.control.update()

    async def _focus_password(self, e: ft.Event[ft.TextField]):
        await self._password.focus()

    # ---- envío --------------------------------------------------------

    async def _submit(self, e):
        self._hide_message()
        if not self._validate():
            self.update()
            return

        self._set_busy(True)
        try:
            token, user = await self.services.auth.login((self._email.value or "").strip(), self._password.value or "")
        except ApiError as error:
            self._set_busy(False)
            self._handle_error(error)
            return

        # La contraseña no se conserva en memoria más de lo necesario.
        self._password.value = ""
        await self.on_success(token, user)

    def _handle_error(self, error: ApiError) -> None:
        if isinstance(error, ValidationError):
            field_errors = {"email": self._email, "password": self._password}
            mapped = False
            for name, control in field_errors.items():
                message = error.field_error(name)
                if message:
                    control.error = message
                    mapped = True
            if not mapped:
                self._show_message("Correo o contraseña incorrectos.", theme.ERROR)
        elif isinstance(error, TooManyRequestsError):
            wait = f" Espera {error.retry_after} segundos" if error.retry_after else " Espera un minuto"
            self._show_message(f"Demasiados intentos de inicio de sesión.{wait} y vuelve a intentarlo.", theme.WARNING)
        elif isinstance(error, (ConnectionFailedError, RequestTimeoutError)):
            self._show_message(f"{error.message} Pulsa «Ingresar» para reintentar.", theme.ERROR)
        else:
            self._show_message(error.message, theme.ERROR)
        self.update()

    async def _check_connection(self, e):
        self._show_message("Consultando el servidor...", theme.INFO)
        self.update()
        try:
            departments = await self.services.departments.list()
            self._show_message(f"Servidor disponible: respondió con {len(departments)} departamentos.", theme.SUCCESS)
        except ApiError as error:
            self._show_message(error.message, theme.ERROR)
        self.update()

    # ---- estado visual ------------------------------------------------

    def _set_busy(self, busy: bool) -> None:
        self._submit_button.disabled = busy
        self._email.disabled = busy
        self._password.disabled = busy
        self._loading.visible = busy
        self.update()

    def _show_message(self, text: str, color: str) -> None:
        self._message.value = text
        self._message.color = color
        self._message.visible = True

    def _hide_message(self) -> None:
        self._message.visible = False
