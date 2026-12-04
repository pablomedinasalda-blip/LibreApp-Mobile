"""Pantalla: Departamentos."""

import flet as ft

from ui.components import PendingScreen


@ft.control
class DepartmentsScreen(PendingScreen):
    def init(self):
        self.title = "Departamentos"
        self.icon = ft.Icons.MAP_OUTLINED
        self.description = (
            "Departamentos de Colombia obtenidos a través del backend LibreApp (API Colombia)."
        )
        self.endpoints = [
            "GET /departamentos",
        ]
        super().init()
