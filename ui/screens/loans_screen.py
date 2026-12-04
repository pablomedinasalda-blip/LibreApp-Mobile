"""Pantalla: Préstamos (administrador) / Mis préstamos (lector)."""

import flet as ft

from ui.components import PendingScreen


@ft.control
class LoansScreen(PendingScreen):
    admin: bool = False

    def init(self):
        self.icon = ft.Icons.SWAP_HORIZ
        if self.admin:
            self.title = "Gestión de préstamos"
            self.subtitle = "Solicitudes, aprobaciones y devoluciones."
            self.description = (
                "Historial en tabla con paginación, filtros y ordenación. El administrador "
                "aprueba, rechaza y registra devoluciones."
            )
            self.endpoints = [
                "GET /loans",
                "POST /loans/{id}/approve",
                "POST /loans/{id}/reject",
                "POST /loans/{id}/return",
            ]
        else:
            self.title = "Mis préstamos"
            self.subtitle = "Consulta el estado de tus préstamos."
            self.description = (
                "Solicitudes e historial de tus préstamos, con edición y eliminación cuando "
                "el estado lo permita."
            )
            self.endpoints = ["GET /loans", "POST /loans", "PATCH /loans/{id}", "DELETE /loans/{id}"]
        super().init()
