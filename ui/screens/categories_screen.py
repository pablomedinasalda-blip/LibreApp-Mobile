"""Pantalla: Categorías."""

import flet as ft

from ui.components import PendingScreen


@ft.control
class CategoriesScreen(PendingScreen):
    def init(self):
        self.title = "Categorías"
        self.icon = ft.Icons.CATEGORY_OUTLINED
        self.description = (
            "Listado y administración de categorías con búsqueda. Una categoría con libros asociados no se puede eliminar (409)."
        )
        self.endpoints = [
            "GET /categories",
            "POST /categories",
            "PATCH /categories/{id}",
            "DELETE /categories/{id}",
        ]
        super().init()
