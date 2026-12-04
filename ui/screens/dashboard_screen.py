"""Pantalla: Dashboard (panel principal)."""

import flet as ft

from ui.components import HeroBanner, PendingScreen


@ft.control
class DashboardScreen(PendingScreen):
    user_name: str = ""
    admin: bool = False

    def init(self):
        self.title = "Panel principal - LibreApp"
        self.subtitle = "Biblioteca Virtual"
        self.icon = ft.Icons.DASHBOARD_OUTLINED
        self.lead = [
            HeroBanner(
                eyebrow_text="Bienvenido a LibreApp",
                title=f"¡Hola, {self.user_name}!",
                subtitle=(
                    "Desde aquí puedes administrar los recursos de tu biblioteca virtual."
                    if self.admin
                    else "Consulta tu actividad y descubre nuevos libros para leer."
                ),
                mobile=self.mobile,
            )
        ]
        self.description = (
            "Aquí se mostrarán las estadísticas de la biblioteca (GET /resumen), los últimos "
            "registros y los gráficos construidos con datos reales de la API."
        )
        self.endpoints = ["GET /resumen", "GET /books", "GET /loans"]
        super().init()
