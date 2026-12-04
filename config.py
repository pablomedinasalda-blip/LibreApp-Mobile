"""Configuración general de LibreApp Mobile.

La URL de la API se define únicamente aquí. Para desarrollo local se puede
sobrescribir con la variable de entorno ``LIBREAPP_API_URL``.
"""

import os

APP_NAME = "LibreApp"

PRODUCTION_API_URL = "https://libreapp.website/api/v1"
# Backend local: `php artisan serve` (8000) o `compose.local.yaml` de Docker (8080).
LOCAL_API_URL = "http://127.0.0.1:8000/api/v1"
LOCAL_DOCKER_API_URL = "http://127.0.0.1:8080/api/v1"

API_BASE_URL = os.getenv("LIBREAPP_API_URL", PRODUCTION_API_URL).rstrip("/")

# Sitio web del mismo backend (registro y recuperación de contraseña solo existen en la web).
WEB_URL = API_BASE_URL.removesuffix("/api/v1")

# Tiempo máximo de espera por petición HTTP, en segundos.
API_TIMEOUT = float(os.getenv("LIBREAPP_API_TIMEOUT", "15"))

# Nombre del dispositivo enviado en POST /login (campo device_name).
DEVICE_NAME = "libreapp-mobile"

# Paginación de la API: 15 por defecto, máximo 100.
DEFAULT_PER_PAGE = 15
MAX_PER_PAGE = 100

# Claves de almacenamiento local: el token va en almacenamiento seguro y el tema en SharedPreferences.
STORAGE_TOKEN_KEY = "libreapp.token"
STORAGE_THEME_KEY = "libreapp.theme_mode"
