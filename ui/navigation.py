
"""Secciones del menú por rol y construcción de cada pantalla.

Los nombres e iconos siguen el menú de LibreApp Web. La interfaz adapta el
menú al rol, pero la autorización real la aplica la API.
"""

from dataclasses import dataclass
from typing import Callable, Optional

import flet as ft

from models import ROLE_ADMIN, ROLE_READER, User
from services import Services
from services.local_database import LocalDatabase
from ui.screens.authors_screen import AuthorsScreen
from ui.screens.books_screen import BooksScreen
from ui.screens.categories_screen import CategoriesScreen
from ui.screens.dashboard_screen import DashboardScreen
from ui.screens.departments_screen import DepartmentsScreen
from ui.screens.loans_screen import LoansScreen


@dataclass(frozen=True)
class ScreenContext:
    services: Services
    user: User
    mobile: bool
    navigate: Callable[[str], None]
    local_db: LocalDatabase


@dataclass(frozen=True)
class Section:
    label: str
    icon: ft.IconData
    factory: Callable[[ScreenContext], ft.Control]
    roles: tuple[str, ...] = (ROLE_ADMIN, ROLE_READER)
    reader_label: Optional[str] = None

    def label_for(self, role: str) -> str:
        return self.reader_label if role == ROLE_READER and self.reader_label else self.label


def _common(c: ScreenContext) -> dict:
    """Propiedades compartidas por las pantallas."""

    return {
        "services": c.services,
        "user": c.user,
        "mobile": c.mobile,
        "local_db": c.local_db,
    }


SECTIONS = [
    Section(
        "Dashboard",
        ft.Icons.HOME_OUTLINED,
        lambda c: DashboardScreen(**_common(c), navigate=c.navigate),
    ),
    Section(
        "Libros",
        ft.Icons.MENU_BOOK_OUTLINED,
        lambda c: BooksScreen(**_common(c)),
        reader_label="Catálogo",
    ),
    Section(
        "Autores",
        ft.Icons.PERSON_OUTLINE,
        lambda c: AuthorsScreen(**_common(c)),
        roles=(ROLE_ADMIN,),
    ),
    Section(
        "Categorías",
        ft.Icons.GRID_VIEW,
        lambda c: CategoriesScreen(**_common(c)),
    ),
    Section(
        "Préstamos",
        ft.Icons.SWAP_HORIZ,
        lambda c: LoansScreen(**_common(c)),
        reader_label="Mis préstamos",
    ),
    Section(
        "Departamentos",
        ft.Icons.MAP_OUTLINED,
        lambda c: DepartmentsScreen(**_common(c)),
    ),
]


def sections_for(user: User) -> list[Section]:
    """Devuelve las secciones permitidas para el rol del usuario."""

    return [section for section in SECTIONS if user.role in section.roles]
