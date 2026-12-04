"""Pantalla: Categorías."""

import flet as ft

from ui.components import PendingScreen


@ft.control
class CategoriesScreen(PendingScreen):
    admin: bool = False

    def init(self):
        self.icon = ft.Icons.GRID_VIEW
        if self.admin:
            self.title = "Gestión de categorías"
            self.subtitle = "Clasificación de los libros de la biblioteca."
            self.description = (
                "Listado y administración de categorías con búsqueda. Una categoría con "
                "libros asociados no se puede eliminar (409)."
            )
            self.endpoints = ["GET /categories", "POST /categories", "PATCH /categories/{id}", "DELETE /categories/{id}"]
        else:
            self.title = "Categorías"
            self.subtitle = "Explora los libros por categoría."
            self.description = "Listado de categorías con búsqueda y número de libros por categoría."
            self.endpoints = ["GET /categories"]
        super().init()
