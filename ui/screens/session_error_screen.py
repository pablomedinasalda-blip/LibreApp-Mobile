"""Pantalla: no se pudo verificar la sesión guardada.

Se muestra cuando GET /me falla por un motivo distinto de 401 (sin conexión,
timeout o error del servidor). La app no puede saber si el token sigue siendo
válido, así que ofrece reintentar o cerrar la sesión.
"""

from dataclasses import field
from typing import Awaitable, Callable

import flet as ft

from ui import theme
from ui.components import muted_text, primary_button, secondary_button
from ui.theme import Palette, Size, Space


@ft.control
class SessionErrorScreen(ft.Container):
    message: str = ""
    mobile: bool = False
    on_retry: Callable[[], Awaitable[None]] | None = field(default=None, metadata={"skip": True})
    on_logout: Callable[[], Awaitable[None]] | None = field(default=None, metadata={"skip": True})

    def init(self):
        self.expand = True
        self.gradient = theme.LOGIN_GRADIENT
        self.padding = Space.L
        self.alignment = ft.Alignment.CENTER
        body = ft.Column(
            spacing=Space.L,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Container(
                    width=64,
                    height=64,
                    border_radius=16,
                    bgcolor=Palette.NAVY,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(ft.Icons.CLOUD_OFF_OUTLINED, size=32, color=Palette.GOLD),
                ),
                ft.Text(
                    "No se pudo verificar tu sesión",
                    size=Size.SECTION + 2,
                    weight=ft.FontWeight.W_800,
                    color=theme.TITLE,
                    text_align=ft.TextAlign.CENTER,
                ),
                muted_text(self.message, size=Size.BODY, text_align=ft.TextAlign.CENTER),
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    wrap=True,
                    spacing=Space.M,
                    run_spacing=Space.M,
                    controls=[
                        primary_button("Reintentar", icon=ft.Icons.REFRESH, on_click=self._retry),
                        secondary_button("Cerrar sesión", icon=ft.Icons.LOGOUT, on_click=self._logout),
                    ],
                ),
            ],
        )
        self.content = ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            alignment=ft.MainAxisAlignment.CENTER,
            controls=[
                ft.ResponsiveRow(
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ft.Container(
                            col={"xs": 12, "sm": 9, "md": 7, "lg": 5, "xl": 4},
                            content=_login_like_card(body, self.mobile),
                        )
                    ],
                )
            ],
        )

    async def _retry(self, e):
        await self.on_retry()

    async def _logout(self, e):
        await self.on_logout()


def _login_like_card(body: ft.Control, mobile: bool) -> ft.Container:
    return ft.Container(
        content=body,
        padding=Space.XXL if mobile else 40,
        bgcolor=theme.SURFACE,
        border_radius=theme.Radius.LOGIN_CARD,
        shadow=theme.Shadow.LOGIN_CARD,
    )
