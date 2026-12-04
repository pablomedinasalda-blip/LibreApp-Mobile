"""Pantalla: Libros."""

import flet as ft

from ui.components import PendingScreen


@ft.control
class BooksScreen(PendingScreen):
    def init(self):
        self.title = "Libros"
        self.icon = ft.Icons.MENU_BOOK_OUTLINED
        self.description = (
            "Listado de libros con búsqueda, filtros por categoría y disponibilidad, paginación y detalle. Los lectores solo ven libros activos."
        )
        self.endpoints = [
            "GET /books",
            "GET /books/{id}",
            "DELETE /books/{id}",
        ]
        super().init()
