"""Pantalla: inicio de sesión.

En esta fase solo incluye la verificación de conexión con la API mediante el
endpoint público GET /departamentos. El login (POST /login, persistencia del
token, GET /me y POST /logout) se implementa en la siguiente fase.
"""

from dataclasses import field

import flet as ft

import config
from services import Services
from services.api_client import ApiError
from ui import theme
from ui.components import LoadingIndicator, ScreenHeader


@ft.control
class LoginScreen(ft.Column):
    # Estado solo de Python: no se serializa hacia el cliente Flet.
    services: Services | None = field(default=None, metadata={"skip": True})

    def init(self):
        self.spacing = 16
        self.scroll = ft.ScrollMode.AUTO
        self._status = ft.Column()
        self.controls = [
            ScreenHeader(title="Iniciar sesión", icon=ft.Icons.LOCK_OUTLINE),
            ft.Text("El inicio de sesión contra la API se implementará en la siguiente fase."),
            ft.Text(f"API configurada: {config.API_BASE_URL}", selectable=True, font_family="monospace", size=13),
            ft.Button(content="Probar conexión con la API", icon=ft.Icons.WIFI_TETHERING, on_click=self._check_connection),
            self._status,
        ]

    async def _check_connection(self, e: ft.Event[ft.Button]):
        self._status.controls = [LoadingIndicator(message="Consultando GET /departamentos...")]
        self.update()
        try:
            departments = await self.services.departments.list()
            self._status.controls = [
                ft.Text(
                    f"Conexión correcta: la API respondió con {len(departments)} departamentos.",
                    color=theme.SUCCESS,
                )
            ]
        except ApiError as error:
            self._status.controls = [ft.Text(error.message, color=theme.ERROR)]
        self.update()
