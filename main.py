"""Punto de entrada de LibreApp Mobile."""

import flet as ft

import config
from services import Services
from ui import theme
from ui.screens.books_screen import BooksScreen
from ui.screens.categories_screen import CategoriesScreen
from ui.screens.dashboard_screen import DashboardScreen
from ui.screens.departments_screen import DepartmentsScreen
from ui.screens.loans_screen import LoansScreen
from ui.screens.login_screen import LoginScreen


class LibreApp:
    """Controlador principal: navegación, tema y servicios compartidos."""

    # (etiqueta, icono, fábrica de pantalla)
    SECTIONS = [
        ("Iniciar sesión", ft.Icons.LOCK_OUTLINE, lambda s: LoginScreen(services=s)),
        ("Panel", ft.Icons.DASHBOARD_OUTLINED, lambda s: DashboardScreen()),
        ("Libros", ft.Icons.MENU_BOOK_OUTLINED, lambda s: BooksScreen()),
        ("Categorías", ft.Icons.CATEGORY_OUTLINED, lambda s: CategoriesScreen()),
        ("Préstamos", ft.Icons.ASSIGNMENT_OUTLINED, lambda s: LoansScreen()),
        ("Departamentos", ft.Icons.MAP_OUTLINED, lambda s: DepartmentsScreen()),
    ]

    def __init__(self, page: ft.Page):
        self.page = page
        self.services = Services()
        self.prefs = ft.SharedPreferences()
        self.content = ft.Container(expand=True, padding=16)
        self.theme_button = ft.IconButton(icon=ft.Icons.DARK_MODE_OUTLINED, tooltip="Cambiar tema", on_click=self.toggle_theme)
        self.drawer = ft.NavigationDrawer(
            selected_index=0,
            on_change=self.on_drawer_change,
            controls=[
                ft.Container(
                    content=ft.Text(config.APP_NAME, size=20, weight=ft.FontWeight.BOLD),
                    padding=ft.Padding.only(left=28, top=16, bottom=12),
                ),
                *[ft.NavigationDrawerDestination(label=label, icon=icon) for label, icon, _ in self.SECTIONS],
            ],
        )

    async def start(self) -> None:
        page = self.page
        page.title = config.APP_NAME
        saved_mode = await self.prefs.get(config.STORAGE_THEME_KEY)
        theme.apply_themes(page, ft.ThemeMode.DARK if saved_mode == "dark" else ft.ThemeMode.LIGHT)
        self._sync_theme_icon()
        page.drawer = self.drawer
        page.appbar = ft.AppBar(
            leading=ft.IconButton(icon=ft.Icons.MENU, tooltip="Menú", on_click=self.open_drawer),
            title=ft.Text(config.APP_NAME),
            actions=[self.theme_button],
        )
        page.on_close = self.on_close
        page.add(ft.SafeArea(content=self.content, expand=True))
        self.show_section(0)

    def show_section(self, index: int) -> None:
        _, _, factory = self.SECTIONS[index]
        self.drawer.selected_index = index
        self.content.content = factory(self.services)
        self.page.update()

    async def open_drawer(self, e: ft.Event[ft.IconButton]) -> None:
        await self.page.show_drawer()

    async def on_drawer_change(self, e: ft.Event[ft.NavigationDrawer]) -> None:
        self.show_section(self.drawer.selected_index)
        await self.page.close_drawer()

    async def toggle_theme(self, e: ft.Event[ft.IconButton]) -> None:
        dark = self.page.theme_mode != ft.ThemeMode.DARK
        self.page.theme_mode = ft.ThemeMode.DARK if dark else ft.ThemeMode.LIGHT
        self._sync_theme_icon()
        self.page.update()
        await self.prefs.set(config.STORAGE_THEME_KEY, "dark" if dark else "light")

    def _sync_theme_icon(self) -> None:
        dark = self.page.theme_mode == ft.ThemeMode.DARK
        self.theme_button.icon = ft.Icons.LIGHT_MODE_OUTLINED if dark else ft.Icons.DARK_MODE_OUTLINED

    async def on_close(self, e) -> None:
        await self.services.client.close()


async def main(page: ft.Page) -> None:
    await LibreApp(page).start()


if __name__ == "__main__":
    ft.run(main)
