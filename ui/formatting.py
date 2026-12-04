"""Interpretación y presentación de fechas y números de la API.

La API devuelve fechas ISO (``2026-12-04T00:00:00.000000Z`` o ``2026-12-04``)
en UTC. Las fechas de préstamo (loan_date, due_date, return_date) son días
de calendario, por lo que se toman sin convertir zona horaria.
"""

from datetime import date, datetime, timezone
from typing import Optional

MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def parse_date(value: Optional[str]) -> Optional[date]:
    """Fecha de calendario a partir de 'AAAA-MM-DD' o de un datetime ISO."""
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def parse_datetime(value: Optional[str]) -> Optional[datetime]:
    """Fecha y hora local a partir de un datetime ISO en UTC."""
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone()


def format_date(value) -> str:
    """dd/mm/aaaa, o «—» si no hay fecha."""
    if isinstance(value, str):
        value = parse_date(value)
    return value.strftime("%d/%m/%Y") if value else "—"


def format_datetime(value) -> str:
    if isinstance(value, str):
        value = parse_datetime(value)
    return value.strftime("%d/%m/%Y %H:%M") if value else "—"


def format_month(key: str) -> str:
    """'2026-12' → 'dic 2026'."""
    try:
        year, month = key.split("-")
        return f"{MONTHS[int(month) - 1]} {year}"
    except (ValueError, IndexError):
        return key


def days_until(value, today: Optional[date] = None) -> Optional[int]:
    """Días que faltan hasta la fecha (negativo si ya pasó)."""
    target = parse_date(value) if isinstance(value, str) else value
    if not target:
        return None
    return (target - (today or date.today())).days


def due_label(value, today: Optional[date] = None) -> str:
    """Texto relativo para una fecha de devolución."""
    days = days_until(value, today)
    if days is None:
        return "—"
    if days < 0:
        return f"vencido hace {-days} día{'s' if days != -1 else ''}"
    if days == 0:
        return "vence hoy"
    return f"vence en {days} día{'s' if days != 1 else ''}"


def format_number(value) -> str:
    """Separador de miles con punto (formato es-CO)."""
    try:
        return f"{int(value):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "—"
