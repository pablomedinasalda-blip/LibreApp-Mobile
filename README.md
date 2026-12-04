# LibreApp Mobile

Aplicación móvil de **LibreApp — Biblioteca Virtual**, desarrollada en **Python + Flet**.

La app no tiene base de datos propia: todos los datos se leen y escriben a través de la **API REST v1** del backend Laravel de LibreApp. Por eso, los cambios hechos en el móvil se ven en la web y viceversa.

> **Estado actual (Fase 1):** hay una base técnica ejecutable con navegación (`NavigationDrawer`), tema claro/oscuro, cliente HTTP central, modelos, validaciones y servicios por entidad. La pantalla de inicio permite **probar la conexión real con la API**. Los módulos funcionales (login, libros, categorías, préstamos, dashboard y departamentos) aún **no están implementados**. Sus pantallas lo indican de forma explícita y no muestran datos ficticios.

## Tecnologías

| Tecnología | Uso |
|---|---|
| Python 3.12 | Lenguaje |
| Flet 1.1.4 | Interfaz multiplataforma (escritorio, web, Android) |
| flet-charts 1.1.4 | Gráficos del dashboard |
| httpx 0.29 | Cliente HTTP asíncrono |
| API LibreApp v1 (Laravel 12 + Sanctum) | Backend y autenticación por token Bearer |

## Requisitos previos

- Python **3.10 o superior** (probado con 3.12.3).
- Git.
- **Ubuntu/Debian:** el paquete de entornos virtuales:
  ```bash
  sudo apt install python3-venv
  ```
- **Windows:** Python desde [python.org](https://www.python.org/downloads/), con la opción *Add python.exe to PATH* marcada.
- Conexión a internet: la primera ejecución de Flet descarga el cliente de escritorio.

## Instalación

### Ubuntu Linux

```bash
git clone https://github.com/pablomedinasalda-blip/LibreApp-Mobile.git
cd LibreApp-Mobile
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### Windows (PowerShell)

```powershell
git clone https://github.com/pablomedinasalda-blip/LibreApp-Mobile.git
cd LibreApp-Mobile
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

> Si PowerShell bloquea la activación, ejecuta una vez:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
> En CMD, la activación es `.venv\Scripts\activate.bat`.

## Configuración de la API

La URL de la API se define en un solo lugar: [`config.py`](config.py). Por defecto se usa producción:

```text
https://libreapp.website/api/v1
```

Para usar el backend local (`php artisan serve`), define la variable de entorno `LIBREAPP_API_URL` antes de ejecutar la app:

```bash
# Linux
export LIBREAPP_API_URL=http://127.0.0.1:8000/api/v1
```

```powershell
# Windows PowerShell
$env:LIBREAPP_API_URL = "http://127.0.0.1:8000/api/v1"
```

Variables opcionales:

| Variable | Por defecto | Descripción |
|---|---|---|
| `LIBREAPP_API_URL` | `https://libreapp.website/api/v1` | URL base de la API |
| `LIBREAPP_API_TIMEOUT` | `15` | Tiempo de espera por petición, en segundos |

No se usa ningún archivo `.env`. Los tokens de sesión se guardan en el almacenamiento local de Flet (`SharedPreferences`) y nunca en el repositorio.

## Ejecutar la aplicación

Con el entorno virtual activado:

```bash
python main.py        # Linux
```

```powershell
python main.py        # Windows
```

Otras formas:

```bash
flet run              # recarga automática al guardar cambios
flet run --web        # en el navegador
```

### Desde Visual Studio Code

1. Abre la carpeta `LibreApp-Mobile` (*Archivo → Abrir carpeta*).
2. Instala las extensiones recomendadas (Python y Python Debugger).
3. Selecciona el intérprete `.venv` (*Ctrl+Shift+P → Python: Select Interpreter*).
4. Pulsa **F5** y elige una configuración:
   - **LibreApp: API producción**
   - **LibreApp: API local (127.0.0.1:8000)**

## Estructura del proyecto

```text
LibreApp-Mobile/
├── main.py                    # Punto de entrada: navegación, tema y servicios
├── config.py                  # URL de la API, timeout y claves de almacenamiento
├── models.py                  # Modelos según los Resources de la API
├── validators.py              # Validaciones locales de formularios
├── requirements.txt
├── services/
│   ├── __init__.py            # Services: agrupa un único ApiClient
│   ├── api_client.py          # Cliente HTTP central y errores HTTP
│   ├── auth_service.py        # /login, /me, /logout
│   ├── books_service.py       # /books
│   ├── categories_service.py  # /categories
│   ├── loans_service.py       # /loans y approve/reject/return
│   ├── dashboard_service.py   # /resumen
│   └── departments_service.py # /departamentos
├── ui/
│   ├── components.py          # Controles reutilizables
│   ├── theme.py               # Temas claro/oscuro y colores de estado
│   └── screens/               # Una pantalla por módulo
└── .vscode/                   # Configuración de ejecución en VS Code
```

### Arquitectura

- **Vista (`ui/`)**: pantallas y controles Flet. Nunca hacen HTTP directamente.
- **Servicios (`services/`)**: un servicio por entidad. Todos comparten un único `ApiClient`.
- **Modelos (`models.py`)**: dataclasses construidas a partir del JSON de la API.
- **`ApiClient`**:
  - Añade `Accept: application/json` y `Authorization: Bearer <token>`.
  - Traduce cada error a una excepción con un mensaje en español:
    - `401` → `UnauthorizedError`
    - `403` → `ForbiddenError`
    - `404` → `NotFoundError`
    - `409` → `ConflictError`
    - `422` → `ValidationError` (con `errors` por campo)
    - `429` → `TooManyRequestsError`
    - `503` → `ServiceUnavailableError`
    - `5xx` → `ServerError`
    - Tiempo de espera agotado → `RequestTimeoutError`
    - Sin conexión → `ConnectionFailedError`

## Indicaciones para el desarrollo

- No inventar rutas, campos ni respuestas: el contrato está en el backend (`routes/api.php`, Form Requests y Resources).
- Los mensajes de la interfaz se escriben en español. Los valores del contrato se mantienen tal cual (`pending`, `active`, `admin`, `reader`...).
- El backend es la autoridad para las reglas de negocio. La app muestra los errores que devuelve la API.
- Antes de hacer commit, revisa `git status` y no incluyas `.env`, tokens ni credenciales.
- Los mensajes de commit se escriben en español y en modo descriptivo.

## Limitaciones conocidas de la API

Detectadas al revisar el backend y la API de producción:

- **Autores:** no existe el endpoint `/authors`. Para crear un libro se necesita `author_id`, y los autores solo se conocen a través de los libros ya existentes.
- **Token inválido en producción:** `GET /me` con un token inválido responde **500 "Server Error"** en vez de 401 (verificado el 2026-12-04). Hay que revisarlo en el backend para que la app pueda distinguir una sesión vencida de una caída del servidor.
- **Errores de reglas de préstamo:** devuelven **422**, no 409:
  - máximo 3 préstamos: `errors.loan`;
  - libro no disponible: `errors.book_id` o `errors.book`;
  - solicitud ya procesada: `errors.loan`.
- **Conflictos (409):**
  - editar un préstamo que no está pendiente;
  - eliminar un préstamo que no está pendiente o rechazado;
  - eliminar una categoría con libros;
  - eliminar un libro con préstamos.
- **Login inválido:** devuelve 422 solo con `message`, sin errores por campo. Está limitado a 5 intentos por minuto (429).
- **Estado `overdue`:** no se encontró en el backend ningún proceso que cambie un préstamo a `overdue`; solo se consulta.
- **Filtros de préstamos:** no hay filtros por fecha en `/loans`. Habrá que filtrar en el cliente sobre datos descargados.
- **Portadas:** la subida de portada usa multipart. Al editar, PHP no procesa multipart en `PUT`/`PATCH`, así que habrá que verificar el envío con `POST` + `_method=PATCH`.
