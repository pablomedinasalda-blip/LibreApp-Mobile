"""Pantalla: no se pudo verificar la sesión guardada.

Se muestra cuando GET /me falla por un motivo distinto de 401 (sin conexión,
timeout o error del servidor). La app no puede saber si el token sigue siendo
válido, así que ofrece reintentar o cerrar la sesión.
"""

from dataclasses import field
from typing import Awaitable, Callable

import flet as ft

from ui import theme


@ft.control
class SessionErrorScreen(ft.Column):
    message: str = ""
    on_retry: Callable[[], Awaitable[None]] | None = field(default=None, metadata={"skip": True})
    on_logout: Callable[[], Awaitable[None]] | None = field(default=None, metadata={"skip": True})

    def init(self):
        self.spacing = 16
        self.horizontal_alignment = ft.CrossAxisAlignment.CENTER
        self.controls = [
            ft.Container(height=24),
            ft.Icon(ft.Icons.CLOUD_OFF_OUTLINED, size=56, color=theme.WARNING),
            ft.Text("No se pudo verificar tu sesión", size=20, weight=ft.FontWeight.BOLD),
            ft.Text(self.message, text_align=ft.TextAlign.CENTER),
            ft.Row(
                alignment=ft.MainAxisAlignment.CENTER,
                wrap=True,
                controls=[
                    ft.FilledButton(content="Reintentar", icon=ft.Icons.REFRESH, on_click=self._retry),
                    ft.OutlinedButton(content="Cerrar sesión", icon=ft.Icons.LOGOUT, on_click=self._logout),
                ],
            ),
        ]

    async def _retry(self, e):
        await self.on_retry()

    async def _logout(self, e):
        await self.on_logout()
