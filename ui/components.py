"""Controles Flet reutilizables."""

import flet as ft

from ui import theme


@ft.control
class ScreenHeader(ft.Row):
    """Encabezado de pantalla con icono y título."""

    title: str = ""
    icon: ft.IconData = ft.Icons.INFO_OUTLINE

    def init(self):
        self.controls = [
            ft.Icon(self.icon, size=28),
            ft.Text(self.title, size=22, weight=ft.FontWeight.BOLD),
        ]


@ft.control
class LoadingIndicator(ft.Row):
    """Indicador de carga con mensaje."""

    message: str = "Cargando..."

    def init(self):
        self.alignment = ft.MainAxisAlignment.CENTER
        self.controls = [ft.ProgressRing(width=20, height=20, stroke_width=2), ft.Text(self.message)]


@ft.control
class PendingScreen(ft.Column):
    """Pantalla base para módulos aún no implementados.

    No muestra datos ficticios: solo indica qué hará el módulo y en qué fase.
    """

    title: str = ""
    icon: ft.IconData = ft.Icons.CONSTRUCTION
    description: str = ""
    endpoints: list[str] | None = None

    def init(self):
        self.spacing = 16
        self.scroll = ft.ScrollMode.AUTO
        endpoint_rows = [ft.Text(f"• {e}", font_family="monospace", size=13) for e in self.endpoints or []]
        self.controls = [
            ScreenHeader(title=self.title, icon=self.icon),
            ft.Text(self.description),
            *([ft.Text("Endpoints de la API:", weight=ft.FontWeight.W_600), *endpoint_rows] if endpoint_rows else []),
            ft.Container(
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.CONSTRUCTION, color=theme.WARNING),
                        ft.Text("Módulo pendiente de implementar.", color=theme.WARNING, expand=True),
                    ]
                ),
                padding=12,
                border_radius=8,
                border=ft.Border.all(1, theme.WARNING),
            ),
        ]


def show_message(page: ft.Page, message: str, kind: str = "info") -> None:
    """Muestra un SnackBar con color según el tipo: info, success, error, warning."""
    colors = {"success": theme.SUCCESS, "error": theme.ERROR, "warning": theme.WARNING, "info": theme.INFO}
    page.show_dialog(ft.SnackBar(content=ft.Text(message, color=ft.Colors.WHITE), bgcolor=colors.get(kind, theme.INFO)))
