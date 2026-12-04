"""Pantalla: Departamentos de Colombia."""

import flet as ft

from ui.components import PendingScreen


@ft.control
class DepartmentsScreen(PendingScreen):
    def init(self):
        self.title = "Departamentos de Colombia"
        self.subtitle = "Información de API Colombia obtenida a través de LibreApp."
        self.icon = ft.Icons.MAP_OUTLINED
        self.description = "Listado de los departamentos con su capital, población, superficie y municipios."
        self.endpoints = ["GET /departamentos"]
        super().init()
