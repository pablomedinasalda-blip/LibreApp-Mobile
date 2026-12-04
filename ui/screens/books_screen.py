"""Pantalla: Libros (administrador) / Catálogo (lector)."""

import flet as ft

from ui.components import HeroBanner, PendingScreen


@ft.control
class BooksScreen(PendingScreen):
    admin: bool = False

    def init(self):
        self.icon = ft.Icons.MENU_BOOK_OUTLINED
        if self.admin:
            self.title = "Gestión de libros"
            self.subtitle = "Inventario de libros de la biblioteca."
            self.description = (
                "Listado de libros con búsqueda, filtros por categoría y disponibilidad, "
                "paginación y detalle."
            )
            self.endpoints = ["GET /books", "GET /books/{id}", "DELETE /books/{id}"]
        else:
            # El catálogo web no tiene encabezado: abre con el banner.
            self.show_header = False
            self.lead = [
                HeroBanner(
                    eyebrow_text="Descubre nuevas historias",
                    title="Catálogo de LibreApp",
                    subtitle="Explora nuestra colección de libros y encuentra tu próxima lectura.",
                    mobile=self.mobile,
                )
            ]
            self.description = "Búsqueda por título, ISBN o autor y detalle de los libros activos."
            self.endpoints = ["GET /books", "GET /books/{id}"]
        super().init()
