"""Pantalla: inicio de sesión contra POST /login.

Reproduce el login de LibreApp Web (auth/login.blade.php y layouts/guest.blade.php):
fondo con degradado navy, tarjeta blanca, etiquetas sobre los campos y botón navy.
"""

from dataclasses import field
from datetime import date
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
from ui.components import LoadingIndicator, labeled_field, link_button, muted_text, text_field
from ui.theme import Palette, Radius, Size, Space

EMAIL_MAX_LENGTH = 255
CARD_PADDING_DESKTOP = 40
CARD_PADDING_MOBILE = 24


@ft.control
class LoginScreen(ft.Container):
    # Estado solo de Python: no se serializa hacia el cliente Flet.
    services: Services | None = field(default=None, metadata={"skip": True})
    on_success: Callable[[str, User], Awaitable[None]] | None = field(default=None, metadata={"skip": True})
    on_toggle_theme: Callable[..., Awaitable[None]] | None = field(default=None, metadata={"skip": True})
    notice: str = ""
    mobile: bool = False
    dark_mode: bool = False

    def init(self):
        self.expand = True
        self.gradient = theme.LOGIN_GRADIENT

        self._email = text_field(
            hint_text="ejemplo@correo.com",
            keyboard_type=ft.KeyboardType.EMAIL,
            autofill_hints=[ft.AutofillHint.EMAIL],
            autofocus=True,
            on_change=self._clear_field_error,
            on_submit=self._focus_password,
        )
        self._password = text_field(
            hint_text="Ingresa tu contraseña",
            password=True,
            can_reveal_password=True,
            autofill_hints=[ft.AutofillHint.PASSWORD],
            on_change=self._clear_field_error,
            on_submit=self._submit,
        )
        self._message = ft.Text(visible=False, size=Size.NAV, weight=ft.FontWeight.W_600)
        self._submit_button = ft.FilledButton(
            content="Iniciar sesión",
            on_click=self._submit,
            expand=True,
            height=54,
            style=ft.ButtonStyle(
                bgcolor=ft.Colors.PRIMARY,
                color=ft.Colors.ON_PRIMARY,
                shape=ft.RoundedRectangleBorder(radius=Radius.INPUT),
                text_style=ft.TextStyle(size=16, weight=ft.FontWeight.W_700, font_family=theme.FONT_FAMILY),
                elevation=0,
            ),
        )
        self._loading = LoadingIndicator(message="Iniciando sesión...", visible=False)

        if self.notice:
            self._show_message(self.notice, theme.WARNING)

        self._card = ft.Container(
            bgcolor=theme.SURFACE,
            border_radius=Radius.LOGIN_CARD,
            shadow=theme.Shadow.LOGIN_CARD,
            padding=CARD_PADDING_MOBILE if self.mobile else CARD_PADDING_DESKTOP,
            content=self._form(),
        )
        self._theme_button = ft.IconButton(
            icon=ft.Icons.LIGHT_MODE_OUTLINED if self.dark_mode else ft.Icons.DARK_MODE_OUTLINED,
            icon_color=Palette.WHITE,
            tooltip="Cambiar tema",
            on_click=self._toggle_theme,
        )
        self.content = ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Row([self._theme_button], alignment=ft.MainAxisAlignment.END),
                # Ancho completo en móvil y una tarjeta de hasta ~460 px en pantallas grandes.
                ft.ResponsiveRow(
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ft.Container(
                            col={"xs": 12, "sm": 9, "md": 7, "lg": 5, "xl": 4},
                            padding=ft.Padding.only(left=Space.L, right=Space.L, bottom=Space.SECTION),
                            content=self._card,
                        )
                    ],
                ),
            ],
        )

    def _form(self) -> ft.Column:
        logo = ft.Container(
            width=64,
            height=64,
            border_radius=16,
            bgcolor=Palette.NAVY,
            shadow=theme.Shadow.HERO,
            alignment=ft.Alignment.CENTER,
            content=ft.Icon(ft.Icons.MENU_BOOK_OUTLINED, size=34, color=Palette.GOLD),
        )
        header = ft.Column(
            spacing=Space.S,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                logo,
                ft.Container(height=Space.S),
                ft.Text(
                    "Bienvenido a LibreApp",
                    size=Size.LOGIN_TITLE,
                    weight=ft.FontWeight.W_800,
                    color=theme.TITLE,
                    text_align=ft.TextAlign.CENTER,
                ),
                muted_text("Tu biblioteca virtual, siempre a tu alcance.", size=Size.NAV, text_align=ft.TextAlign.CENTER),
            ],
        )
        return ft.Column(
            spacing=Space.XL,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                header,
                ft.Container(height=Space.XS),
                labeled_field("Correo electrónico", self._email),
                ft.Column(
                    spacing=Space.XS,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    controls=[
                        labeled_field("Contraseña", self._password),
                        ft.Row(
                            [link_button("¿Olvidaste tu contraseña?", url=f"{config.WEB_URL}/forgot-password")],
                            alignment=ft.MainAxisAlignment.END,
                        ),
                    ],
                ),
                self._message,
                ft.Row([self._submit_button]),
                self._loading,
                ft.Divider(height=1, color=theme.BORDER),
                ft.Column(
                    spacing=0,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        muted_text("¿Todavía no tienes una cuenta?", size=Size.NAV),
                        link_button("Crear una cuenta", url=f"{config.WEB_URL}/register"),
                        link_button("Probar conexión con el servidor", on_click=self._check_connection),
                        muted_text(f"Servidor: {config.API_BASE_URL}", size=11, selectable=True),
                    ],
                ),
                muted_text(
                    f"© {date.today().year} LibreApp Biblioteca Virtual. Todos los derechos reservados.",
                    size=11,
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
        )

    def set_mobile(self, mobile: bool) -> None:
        """Ajusta el relleno de la tarjeta al cruzar el punto de corte, sin perder lo escrito."""
        if mobile != self.mobile:
            self.mobile = mobile
            self._card.padding = CARD_PADDING_MOBILE if mobile else CARD_PADDING_DESKTOP
            self.update()

    async def _toggle_theme(self, e):
        if self.on_toggle_theme:
            await self.on_toggle_theme(e)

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
            self._show_message(f"{error.message} Pulsa «Iniciar sesión» para reintentar.", theme.ERROR)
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
