
"""Base de las pantallas funcionales: acceso a servicios, usuario, diseño y mensajes."""

from dataclasses import field

import flet as ft

from models import User
from services import Services
from services.local_database import LocalDatabase
from ui.components import PageHeader, show_message
from ui.theme import Space


@ft.control
class Screen(ft.Column):
    """Pantalla con desplazamiento vertical y estructura de la web."""

    services: Services | None = field(default=None, metadata={"skip": True})
    user: User | None = field(default=None, metadata={"skip": True})
    local_db: LocalDatabase | None = field(default=None, metadata={"skip": True})

    mobile: bool = False

    title: str = ""
    subtitle: str = ""

    def init(self):
        self.expand = True
        self.scroll = ft.ScrollMode.AUTO
        self.spacing = Space.L if self.mobile else Space.XL
        self.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
        self.controls = [*self.header(), *self.build_content()]

    def header(self) -> list[ft.Control]:
        return [
            PageHeader(
                title=self.title,
                subtitle=self.subtitle,
                mobile=self.mobile,
            )
        ] if self.title else []

    def build_content(self) -> list[ft.Control]:
        return []

    def did_mount(self):
        self.mounted = True
        self.page.run_task(self.load)

    def will_unmount(self):
        self.mounted = False

    def update(self):
        # Las cargas son asíncronas: si el usuario cambió de sección,
        # no se actualiza una pantalla que ya no está montada.
        if getattr(self, "mounted", False):
            super().update()

    async def load(self):
        """Carga inicial de datos (opcional)."""

    @property
    def is_admin(self) -> bool:
        return bool(self.user and self.user.is_admin)

    def notify(self, message: str, kind: str = "info") -> None:
        show_message(self.page, message, kind)
