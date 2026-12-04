"""Pantalla: Formulario de libro."""

import flet as ft

from ui.components import PendingScreen


@ft.control
class BookFormScreen(PendingScreen):
    def init(self):
        self.title = "Formulario de libro"
        self.icon = ft.Icons.EDIT_NOTE
        self.description = (
            "Creación y edición de libros (solo administrador) con validaciones locales y errores 422 por campo."
        )
        self.endpoints = [
            "POST /books",
            "PATCH /books/{id}",
        ]
        super().init()
