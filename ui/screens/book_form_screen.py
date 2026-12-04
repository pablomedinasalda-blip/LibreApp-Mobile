"""Pantalla: registro y edición de libros (administrador)."""

import flet as ft

from ui.components import PendingScreen


@ft.control
class BookFormScreen(PendingScreen):
    def init(self):
        self.title = "Registrar nuevo libro"
        self.subtitle = "Completa la información del libro."
        self.icon = ft.Icons.LIBRARY_ADD_OUTLINED
        self.description = (
            "Creación y edición de libros con validaciones locales y errores 422 mostrados "
            "junto a cada campo."
        )
        self.endpoints = ["POST /books", "PATCH /books/{id}"]
        super().init()
