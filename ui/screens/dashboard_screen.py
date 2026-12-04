"""Pantalla: Panel."""

import flet as ft

from ui.components import PendingScreen


@ft.control
class DashboardScreen(PendingScreen):
    def init(self):
        self.title = "Panel"
        self.icon = ft.Icons.DASHBOARD_OUTLINED
        self.description = (
            "Indicadores de la biblioteca, últimos registros y gráficos (BarChart, PieChart, LineChart) construidos con datos reales de la API."
        )
        self.endpoints = [
            "GET /resumen",
            "GET /books",
            "GET /loans",
        ]
        super().init()
