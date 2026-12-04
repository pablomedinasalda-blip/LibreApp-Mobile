"""Configuración general de LibreApp Mobile.

La URL de la API se define únicamente aquí. Para desarrollo local se puede
sobrescribir con la variable de entorno ``LIBREAPP_API_URL``.
"""

import os

APP_NAME = "LibreApp"

PRODUCTION_API_URL = "https://libreapp.website/api/v1"
# Backend local: LIBREAPP_API_URL=http://127.0.0.1:8000/api/v1 (php artisan serve) o :8080 (Docker).

API_BASE_URL = os.getenv("LIBREAPP_API_URL", PRODUCTION_API_URL).rstrip("/")

# Sitio web del mismo backend (registro y recuperación de contraseña solo existen en la web).
WEB_URL = API_BASE_URL.removesuffix("/api/v1")

# Tiempo máximo de espera por petición HTTP, en segundos.
API_TIMEOUT = float(os.getenv("LIBREAPP_API_TIMEOUT", "15"))
# Subida de portadas (multipart): más margen que una petición JSON.
UPLOAD_TIMEOUT = 60.0

# Nombre del dispositivo enviado en POST /login (campo device_name).
DEVICE_NAME = "libreapp-mobile"

# Máximo de registros por página que acepta la API (por defecto envía 15).
MAX_PER_PAGE = 100

# Claves de almacenamiento local: el token va en almacenamiento seguro y el tema en SharedPreferences.
STORAGE_TOKEN_KEY = "libreapp.token"
STORAGE_THEME_KEY = "libreapp.theme_mode"
