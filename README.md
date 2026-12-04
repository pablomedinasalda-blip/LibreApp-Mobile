# LibreApp Mobile

Aplicación móvil de **LibreApp — Biblioteca Virtual**, desarrollada en **Python + Flet**.

La app no tiene base de datos propia: todos los datos se leen y escriben a través de la **API REST v1** del backend Laravel de LibreApp. Por eso, los cambios hechos en el móvil se ven en la web y viceversa.

> **Estado actual:** está implementado el **módulo de autenticación**: inicio de sesión contra `POST /login`, token en almacenamiento seguro, restauración de sesión con `GET /me`, menú según el rol (`admin` / `reader`) y cierre de sesión con `POST /logout`. Los demás módulos (libros, categorías, préstamos, dashboard y departamentos) aún **no están implementados**. Sus pantallas lo indican de forma explícita y no muestran datos ficticios.

## Identidad visual

La app reproduce el sistema visual de LibreApp Web (`resources/css/app.css` y las vistas Blade), centralizado en [`ui/theme.py`](ui/theme.py) y [`ui/components.py`](ui/components.py). Las pantallas no definen colores ni medidas propias.

| Elemento | Valor (igual que la web) |
|---|---|
| Colores de marca | Navy `#172b4d`, azul `#294c72`, dorado `#d9a441`, fondo `#f4f6fa` |
| Texto | `#263449`; secundario `#718096`; bordes `#e5e9f0` |
| Tipografía | Figtree (400 a 800); títulos de página en 24 px / 800 |
| Tarjetas | Blancas, radio 15, borde y sombra suave |
| Botones | Radio 9 (12 en el login); navy, dorado, secundario blanco y rojo de peligro |
| Menú | Navy de 270 px, marca «L» dorada, «MENÚ PRINCIPAL» en dorado, activo en azul con borde dorado |
| Estados de préstamo | Mismos colores que los badges de la web (pendiente, activo, devuelto, vencido, rechazado) |

Diseño responsive con los mismos puntos de corte que la web:

- **Hasta 767 px (móvil):** barra superior navy con el botón ☰ dorado y menú desplegable (`NavigationDrawer`); márgenes de 18 px.
- **Desde 768 px (tablet y escritorio):** menú lateral fijo; márgenes de 24 px (tablet) o 30 px (escritorio).
- El diseño cambia al redimensionar la ventana sin perder la sección ni lo escrito en el login.

El tema oscuro (requisito del proyecto) no existe en la web: se deriva de la misma paleta navy.

## Proyectos y arquitectura

LibreApp se compone de dos repositorios independientes, cada uno con su propio historial Git:

| Proyecto | Repositorio | Carpeta local de trabajo |
|---|---|---|
| Backend web y API (Laravel 12) | [pablomedinasalda-blip/LibreApp](https://github.com/pablomedinasalda-blip/LibreApp) | `~/Documents/LibreApp-Web` |
| Aplicación móvil (Python + Flet) | [pablomedinasalda-blip/LibreApp-Mobile](https://github.com/pablomedinasalda-blip/LibreApp-Mobile) (privado) | `~/Documents/LibreApp-Mobile` |

Ningún proyecto contiene al otro: no hay submódulos ni código del backend en este repositorio.

```text
┌─────────────────────┐   HTTPS + JSON (API REST v1)     ┌───────────────────────────┐
│  LibreApp Mobile    │ ───────────────────────────────▶ │  LibreApp (Laravel 12)    │
│  Flet · services/   │   Authorization: Bearer <token>  │  /api/v1 · Sanctum        │
│  ApiClient (httpx)  │ ◀─────────────────────────────── │  Policies · Form Requests │
└─────────────────────┘                                  └─────────────┬─────────────┘
                                                                       │
┌─────────────────────┐   Navegador (Blade, sesión web)                │
│  LibreApp Web       │ ─────────────────────────────▶  misma base de datos (TiDB / MySQL)
└─────────────────────┘
```

- **Despliegue del backend:** servicio Docker en Render (`libreapp-2dl6.onrender.com`, dominio `libreapp.website`) con base de datos TiDB Cloud (MySQL compatible, conexión SSL).
- La app móvil **no tiene base de datos**: todo lo que muestra o guarda pasa por la API, así que la web y el móvil trabajan sobre los mismos registros.
- **Autenticación:** `POST /login` devuelve un token Sanctum (7 días) que se envía como `Authorization: Bearer <token>`. `POST /logout` lo revoca.
- **Formato:** las peticiones envían `Accept: application/json` y cuerpo JSON (multipart solo para portadas de libros).
- **Autoridad:** el backend aplica permisos (`admin` / `reader`) y reglas de negocio. La app solo refleja sus respuestas.
- **Altas de usuarios:** la API no tiene endpoint de registro. Los usuarios se crean desde la web.

## Tecnologías

| Tecnología | Uso |
|---|---|
| Python 3.12 | Lenguaje |
| Flet 1.1.4 | Interfaz multiplataforma (escritorio, web, Android) |
| flet-charts 1.1.4 | Gráficos del dashboard |
| httpx 0.29 | Cliente HTTP asíncrono |
| flet-secure-storage 1.1.4 | Token de sesión en el almacén seguro del sistema operativo |
| Figtree (OFL) | Tipografía de LibreApp Web, incluida en `assets/fonts/` |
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

Para usar un backend local, define la variable de entorno `LIBREAPP_API_URL` antes de ejecutar la app:

| Backend local | URL de la API |
|---|---|
| `php artisan serve` | `http://127.0.0.1:8000/api/v1` |
| Docker (`compose.local.yaml` del backend) | `http://127.0.0.1:8080/api/v1` |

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

No se usa ningún archivo `.env`. El token de sesión se guarda en el almacén seguro del sistema operativo (`flet-secure-storage`: Keychain, Android Keystore, Windows Credential Manager o libsecret en Linux) y nunca en el repositorio. Las contraseñas no se guardan.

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
   - **LibreApp: API local Docker (127.0.0.1:8080)**

## Ejecutar ambos proyectos en desarrollo

Por defecto la app móvil usa la API de producción, así que **no es necesario levantar el backend** para desarrollar. Para trabajar con un backend local, el repositorio web documenta su instalación en su propio README. En resumen:

**Opción A — Docker** (requiere Docker y Docker Compose):

```bash
cd ~/Documents/LibreApp-Web
cp .env.docker.example .env.docker     # completar APP_KEY y contraseñas locales
docker compose -f compose.local.yaml up -d --build
# API disponible en http://127.0.0.1:8080/api/v1
```

**Opción B — PHP nativo** (requiere PHP 8.2, Composer, Node.js y MySQL):

```bash
cd ~/Documents/LibreApp-Web
composer install && npm install && npm run build
cp .env.example .env && php artisan key:generate
php artisan migrate
php artisan serve                       # API en http://127.0.0.1:8000/api/v1
```

Después, en otra terminal:

```bash
cd ~/Documents/LibreApp-Mobile
source .venv/bin/activate
LIBREAPP_API_URL=http://127.0.0.1:8080/api/v1 python main.py   # o :8000 según la opción
```

La base de datos local empieza vacía: hay que crear al menos un usuario `admin` y otro `reader` desde la web local para probar el login.

## Pruebas de autenticación (admin y reader)

Hacen falta dos cuentas **existentes** en el backend que se esté usando: una con rol `admin` y otra con rol `reader`. Las cuentas se crean desde la web; la API no tiene registro.

Las credenciales **nunca** se escriben en el código, el README ni ningún archivo versionado:

- **En la app:** el usuario las escribe en la pantalla de inicio de sesión. Solo se guarda el token devuelto por la API, en el almacén seguro del sistema, y se borra al cerrar sesión.
- **Prueba por terminal:** el script `scripts/probar_autenticacion.py` pide el correo y la contraseña sin mostrarla, comprueba el perfil con lecturas reales y al final revoca su token con `POST /logout`:

```bash
source .venv/bin/activate
python scripts/probar_autenticacion.py admin
python scripts/probar_autenticacion.py reader
```

Comprueba, para cada perfil:

| Paso | admin | reader |
|---|---|---|
| `POST /login` devuelve token y rol | rol `admin` | rol `reader` |
| `GET /me` valida el token | ✔ | ✔ |
| `GET /resumen`, `/books`, `/categories`, `/loans` | ✔ | ✔ |
| Restricciones del rol | — | solo libros activos y solo sus préstamos |

Opcionalmente, las credenciales pueden darse como variables **de la sesión actual de la terminal** (`LIBREAPP_ADMIN_EMAIL`, `LIBREAPP_ADMIN_PASSWORD`, `LIBREAPP_READER_EMAIL`, `LIBREAPP_READER_PASSWORD`). Es preferible el modo interactivo, porque así las contraseñas no quedan en el historial del shell.

### Flujo de sesión en la app

| Situación | Comportamiento |
|---|---|
| Primera apertura / sin token | Pantalla de inicio de sesión |
| Formulario incompleto o correo inválido | Error junto al campo, sin llamar a la API |
| `422` credenciales inválidas | «Correo o contraseña incorrectos.» (o el error del campo si la API lo indica) |
| `429` demasiados intentos | Aviso con la espera indicada por `Retry-After` |
| Sin conexión / tiempo agotado | Mensaje y opción de reintentar |
| Login correcto | Token en almacén seguro y menú según el rol |
| Reabrir la app con token | `GET /me` valida el token y restaura la sesión |
| `401` en cualquier ruta protegida | Se borra la sesión y se vuelve al login con aviso |
| `GET /me` falla por otra causa (500, red) | Pantalla «No se pudo verificar tu sesión» con *Reintentar* y *Cerrar sesión* |
| Cerrar sesión (con confirmación) | `POST /logout` y borrado local, aunque la API falle |

Menú por rol (la API sigue siendo la que autoriza cada operación):

| `admin` | `reader` |
|---|---|
| Dashboard · Libros · Registrar libro · Categorías · Préstamos · Departamentos | Dashboard · Catálogo · Categorías · Mis préstamos · Departamentos |

## Estado de las pruebas

### Verificado con API simulada (sin conexión a producción)

`tests/prueba_flujo_autenticacion.py` abre la app real de Flet y recorre el flujo de sesión contra un transporte HTTP **simulado** que reproduce las respuestas de `AuthController`. Usa cuentas ficticias que solo existen dentro de la simulación y una clave propia del almacenamiento seguro, así que no afecta a la sesión real.

```bash
python tests/prueba_flujo_autenticacion.py      # resultado esperado: 17/17 comprobaciones correctas
```

Cubre: validación local del formulario, 422, 429 con `Retry-After`, sin conexión, login `admin` y `reader` con su menú, token en almacenamiento seguro, restauración con `GET /me`, 401 en ruta protegida, 500 al restaurar y cierre de sesión.

### Verificado contra producción (sin credenciales)

- `GET /departamentos` responde 200.
- `POST /login` con datos incompletos o credenciales falsas responde 422.
- Las rutas protegidas sin token responden 401.

### Pendiente contra producción

- **Login real con cuentas `admin` y `reader`:** bloqueado porque falta la tabla `personal_access_tokens` en la base de datos de producción (ver «Limitaciones»). Cuando se corrija, se valida con `python scripts/probar_autenticacion.py admin|reader` y desde la app.
- **Restauración de sesión, `401` real y `POST /logout`** con un token de producción.
- **Sincronización web ↔ móvil** de datos.

## Estructura del proyecto

```text
LibreApp-Mobile/
├── main.py                    # Punto de entrada: navegación, tema y servicios
├── config.py                  # URL de la API, timeout y claves de almacenamiento
├── models.py                  # Modelos según los Resources de la API
├── validators.py              # Validaciones locales de formularios
├── requirements.txt
├── scripts/
│   └── probar_autenticacion.py # Prueba de login por perfil contra la API real (sin guardar credenciales)
├── tests/
│   └── prueba_flujo_autenticacion.py # Flujo de sesión completo con API simulada
├── services/
│   ├── __init__.py            # Services: agrupa un único ApiClient
│   ├── api_client.py          # Cliente HTTP central y errores HTTP
│   ├── auth_service.py        # /login, /me, /logout y restauración de sesión
│   ├── session_store.py       # Token en almacenamiento seguro
│   ├── books_service.py       # /books
│   ├── categories_service.py  # /categories
│   ├── loans_service.py       # /loans y approve/reject/return
│   ├── dashboard_service.py   # /resumen
│   └── departments_service.py # /departamentos
├── ui/
│   ├── components.py          # Componentes visuales reutilizables (menú, tarjetas, botones...)
│   ├── theme.py               # Sistema visual: colores, tipografía, medidas y temas
│   └── screens/               # Una pantalla por módulo (login, error de sesión, ...)
├── assets/fonts/              # Figtree (tipografía de la web) y su licencia OFL
└── .vscode/                   # Configuración de ejecución en VS Code
```

### Capas de la app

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

## Contrato de la API y limitaciones conocidas

Contrato verificado contra el código del backend (`main` en `ae60a7d`, 2026-12-02) y contra la API de producción (2026-12-04).

### Endpoints (`/api/v1`)

| Método | Ruta | Acceso |
|---|---|---|
| POST | `/login` | Público (5 intentos/minuto) |
| GET | `/departamentos` | Público |
| POST | `/logout` · GET `/me` · GET `/resumen` | Autenticado |
| GET / POST | `/books` | Autenticado · crear solo `admin` |
| GET / PUT / PATCH / DELETE | `/books/{id}` | Lector solo ve libros activos · escritura `admin` |
| GET / POST | `/categories` | Autenticado · crear solo `admin` |
| GET / PUT / PATCH / DELETE | `/categories/{id}` | Escritura `admin` |
| GET / POST | `/loans` | Autenticado · el lector solo ve los suyos |
| GET / PUT / PATCH / DELETE | `/loans/{id}` | `admin` o propietario |
| POST | `/loans/{id}/approve` · `/reject` · `/return` | `admin` |

### Limitaciones y diferencias detectadas

- **Autores:** no existe `/authors` en la API (producción responde 404). La gestión de autores solo está en la web. Para crear un libro se necesita `author_id`, y desde el móvil los autores solo se conocen a través de los libros ya existentes (`author: {id, name}`).
- **Registro de usuarios:** no hay endpoint de registro; los campos `documento` y `telefono` del usuario no se exponen en la API.
- **Token inválido en producción (500):** cualquier token con formato válido que no existe responde **500** en lugar de 401, en todas las rutas protegidas. El fallo ocurre exactamente cuando Sanctum consulta la tabla `personal_access_tokens` (**causa confirmada** en los logs de Render el 2026-12-04: `SQLSTATE[42S02] ... Table 'libreapp.personal_access_tokens' doesn't exist`; la migración `2026_11_30_011044_create_personal_access_tokens_table` no se ha aplicado en producción y el despliegue no ejecuta migraciones). Mientras tanto, si `GET /me` responde 500 al reabrir la app, se ofrece reintentar o cerrar sesión en lugar de suponer que el token es inválido.
- **Fechas:** `loan_date`, `due_date` y `return_date` se serializan como fecha-hora ISO (`AAAA-MM-DDT00:00:00.000000Z`), no como `AAAA-MM-DD`.
- **Errores de reglas de préstamo:** devuelven **422**, no 409:
  - máximo 3 préstamos: `errors.loan`;
  - libro no disponible: `errors.book_id` o `errors.book`;
  - solicitud ya procesada: `errors.loan`.
- **Conflictos (409):**
  - editar un préstamo que no está pendiente;
  - eliminar un préstamo que no está pendiente o rechazado;
  - eliminar una categoría con libros;
  - eliminar un libro con préstamos.
- **Login inválido:** devuelve 422 solo con `message`, sin errores por campo. Si faltan campos, sí devuelve `errors` por campo.
- **Estado `overdue`:** el backend no tiene ningún proceso que cambie un préstamo a `overdue`; solo lo consulta.
- **Listados:** `/books` y `/loans` se ordenan por más recientes y `/categories` por nombre. No hay parámetros de ordenación ni filtros por fecha, así que ordenar y filtrar por fecha se hace en el cliente sobre los datos descargados.
- **Portadas:** la subida usa multipart. Al editar, PHP no procesa multipart en `PUT`/`PATCH`, así que habrá que verificar el envío con `POST` + `_method=PATCH`.
