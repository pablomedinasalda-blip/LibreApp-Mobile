"""Pantalla: Préstamos."""

import flet as ft

from ui.components import PendingScreen


@ft.control
class LoansScreen(PendingScreen):
    def init(self):
        self.title = "Préstamos"
        self.icon = ft.Icons.ASSIGNMENT_OUTLINED
        self.description = (
            "Solicitudes e historial de préstamos en DataTable con paginación, filtros y ordenación. El administrador aprueba, rechaza y registra devoluciones."
        )
        self.endpoints = [
            "GET /loans",
            "POST /loans",
            "PATCH /loans/{id}",
            "DELETE /loans/{id}",
            "POST /loans/{id}/approve",
            "POST /loans/{id}/reject",
            "POST /loans/{id}/return",
        ]
        super().init()
