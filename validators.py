"""Validaciones locales de formularios.

Reflejan las reglas de los Form Requests de la API para dar retroalimentación
inmediata, pero nunca reemplazan la validación del servidor. Cada función
devuelve ``None`` si el valor es válido o un mensaje de error en español.
"""

import re
from datetime import date
from typing import Optional

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ISBN_PATTERN = re.compile(r"^[0-9Xx-]+$")
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def required(value: Optional[str], label: str = "Este campo") -> Optional[str]:
    if value is None or not str(value).strip():
        return f"{label} es obligatorio."
    return None


def max_length(value: Optional[str], limit: int, label: str = "Este campo") -> Optional[str]:
    if value and len(value) > limit:
        return f"{label} no puede superar {limit} caracteres."
    return None


def min_length(value: Optional[str], limit: int, label: str = "Este campo") -> Optional[str]:
    if value and len(value.strip()) < limit:
        return f"{label} debe tener al menos {limit} caracteres."
    return None


def email(value: Optional[str]) -> Optional[str]:
    if value and not EMAIL_PATTERN.match(value.strip()):
        return "Ingresa un correo electrónico válido."
    return None


def integer_in_range(
    value: Optional[str],
    minimum: Optional[int] = None,
    maximum: Optional[int] = None,
    label: str = "Este campo",
) -> Optional[str]:
    if value is None or str(value).strip() == "":
        return None
    try:
        number = int(str(value).strip())
    except ValueError:
        return f"{label} debe ser un número entero."
    if minimum is not None and number < minimum:
        return f"{label} debe ser mayor o igual a {minimum}."
    if maximum is not None and number > maximum:
        return f"{label} debe ser menor o igual a {maximum}."
    return None


def isbn(value: Optional[str]) -> Optional[str]:
    if value and not ISBN_PATTERN.match(value.strip()):
        return "El ISBN solo puede contener números, guiones y la letra X."
    return None


def slug(value: Optional[str]) -> Optional[str]:
    if value and not SLUG_PATTERN.match(value.strip()):
        return "El slug solo admite minúsculas, números y guiones."
    return None


def date_not_after(value: Optional[date], limit: date, label: str = "La fecha") -> Optional[str]:
    if value and value > limit:
        return f"{label} no puede ser posterior a {limit.isoformat()}."
    return None


def first_error(*results: Optional[str]) -> Optional[str]:
    """Devuelve el primer mensaje de error de una cadena de validaciones."""
    return next((r for r in results if r), None)
