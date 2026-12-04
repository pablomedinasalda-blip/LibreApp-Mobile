"""Temas claro/oscuro y paleta de estados de LibreApp."""

import flet as ft

SEED_COLOR = ft.Colors.INDIGO

SUCCESS = ft.Colors.GREEN_700
ERROR = ft.Colors.RED_700
WARNING = ft.Colors.AMBER_800
INFO = ft.Colors.BLUE_700

# Colores por estado de préstamo (valores del contrato API).
LOAN_STATUS_COLORS = {
    "pending": ft.Colors.AMBER_800,
    "active": ft.Colors.BLUE_700,
    "overdue": ft.Colors.RED_700,
    "returned": ft.Colors.GREEN_700,
    "rejected": ft.Colors.GREY_600,
}

LOAN_STATUS_LABELS = {
    "pending": "Pendiente",
    "active": "Activo",
    "overdue": "Vencido",
    "returned": "Devuelto",
    "rejected": "Rechazado",
}


def apply_themes(page: ft.Page, mode: ft.ThemeMode = ft.ThemeMode.LIGHT) -> None:
    page.theme = ft.Theme(color_scheme_seed=SEED_COLOR)
    page.dark_theme = ft.Theme(color_scheme_seed=SEED_COLOR)
    page.theme_mode = mode
