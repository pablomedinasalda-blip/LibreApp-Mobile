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
| Aplicación móvil (Python + Flet) | [pablomedinasalda-blip/LibreApp-Mobile](https://github.com/pablomedinasalda-blip/LibreApp-Mobile) | `~/Documents/LibreApp-Mobile` |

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

La base de datos local empieza vacía. Para probar el login, registra dos cuentas en la web local (el registro siempre crea lectores) y convierte una en administrador:

```bash
php artisan tinker --execute "App\Models\User::where('email', 'correo-del-admin')->update(['role' => 'admin']);"
```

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
| Dashboard · Libros · Autores · Categorías · Préstamos · Departamentos | Dashboard · Catálogo · Categorías · Mis préstamos · Departamentos |

## Módulos

| Módulo | Administrador | Lector |
|---|---|---|
| **Dashboard** | Indicadores globales, libros por categoría (barras), préstamos por estado (circular), préstamos por mes (líneas), préstamos y libros recientes. Las tarjetas llevan al módulo correspondiente. | Sus préstamos por estado, límite de 3 préstamos, próximas devoluciones con días restantes y vencidos |
| **Libros / Catálogo** | Tabla paginada con orden en el servidor, búsqueda, filtros (categoría, autor, estado, disponibilidad), crear/editar con portada (JPG, PNG o WEBP de hasta 2 MB) y eliminar | Cuadrícula con portada firmada, búsqueda, filtros, detalle y solicitud de préstamo con avisos de disponibilidad y del límite |
| **Autores** | CRUD con búsqueda y número de libros; no se elimina un autor con libros (409) | — |
| **Categorías** | CRUD con el slug generado a partir del nombre, como en la web; libros por categoría y gráficos de barras y circular | Consulta, gráficos y libros de cada categoría |
| **Préstamos** | Filtros en el servidor (texto, estado, usuario, categoría, rango de fechas por campo), ordenación, aprobar, rechazar, registrar devolución e historial | Sus préstamos: solicitar, editar notas o eliminar mientras está pendiente, eliminar rechazados e historial |
| **Departamentos** | Búsqueda, orden y detalle | Igual |

Comportamiento común:

- Los errores 422 aparecen junto a cada campo del formulario; 403, 404 y 409 se muestran con el mensaje del servidor traducido.
- Después de cada operación se recarga la vista afectada, así que tablas, tarjetas y gráficos muestran el estado real del servidor.
- Los préstamos vencidos los marca el backend (comando `loans:mark-overdue` y un middleware que lo ejecuta como máximo cada 10 minutos, compatible con Render Free). Cada cambio de estado queda en el historial (`/loans/{id}/events`).
- La interfaz se adapta a escritorio (menú lateral) y a móvil (menú inferior y diseño de una columna).

## Pruebas

```bash
pip install -r requirements-dev.txt
```

| Prueba | Qué cubre | Backend | Resultado |
|---|---|---|---|
| `pytest` (`tests/test_unitarias.py`) | Traducción de mensajes, fechas, validaciones, modelos y cliente HTTP simulado (401, 403, 404, 409, 422, 429, 500, sin conexión, filtros y portada multipart) | Ninguno | 23/23 |
| `pytest -m integration` (`tests/test_integracion_api.py`) | Permisos por rol, 401 sin token, CRUD de autores, categorías y libros, filtros, orden y paginación, ciclo completo del préstamo con historial, rechazo, límite de 3 préstamos y dashboard | Local | 9/9 |
| `tests/prueba_interfaz_modulos.py` | La app real de Flet usada como un usuario: validaciones junto al campo, 422 del servidor, 409, CRUD desde formularios, solicitud y aprobación de préstamos, historial y actualización del dashboard | Local | 16/16 |
| `tests/prueba_flujo_autenticacion.py` | Flujo de sesión completo (login, restauración, 401, 429, sin conexión, cierre) | Simulado | 17/17 |
| `scripts/probar_autenticacion.py admin\|reader` | Login real por perfil con lecturas y revocación del token | Producción | Correcto con ambos perfiles |
| `scripts/probar_sincronizacion.py [--con-web]` | Sincronización web ↔ móvil, portada firmada y préstamo entre roles; limpia lo que crea | Producción | Correcto en producción con `--con-web` |

Las pruebas de integración y de interfaz **crean registros**, así que se niegan a ejecutarse contra producción. Usan una copia local del backend:

```bash
export LIBREAPP_TEST_API_URL=http://127.0.0.1:8080/api/v1
export LIBREAPP_TEST_ADMIN_EMAIL=... LIBREAPP_TEST_ADMIN_PASSWORD=...
export LIBREAPP_TEST_READER_EMAIL=... LIBREAPP_TEST_READER_PASSWORD=...
python -m pytest -m integration
python tests/prueba_interfaz_modulos.py
```

`scripts/probar_sincronizacion.py` sí está pensado para producción: pide las credenciales sin mostrarlas, usa el prefijo `PRUEBA-SYNC` y elimina al terminar el préstamo, el libro (con su portada del bucket), la categoría y el autor que creó.

## Sincronización con LibreApp Web

La app no tiene base de datos propia: lee y escribe a través de la API del mismo backend que sirve la web. Por eso:

- Lo que se crea o cambia en el móvil aparece en la web en la siguiente carga, y al revés.
- Las pantallas recargan sus datos después de cada operación y al volver a abrirlas.
- Las validaciones de los formularios siguen las mismas reglas que la API y la web.
- Como en la web, las tablas muestran un número consecutivo («N.º») y no el id interno, que en TiDB salta por bloques (1, 2030001…).
- Los mensajes de éxito y de error son los mismos textos que muestra la web para la misma operación.

La sincronización se verificó en producción con `scripts/probar_sincronizacion.py --con-web`. La prueba:

1. Crea un autor, una categoría y un libro con portada desde la API, y los encuentra en el catálogo público de la web.
2. Descarga la portada con su URL firmada.
3. Hace que el lector solicite el libro, que el administrador rechace la solicitud y que el lector la elimine, revisando el historial.
4. Desactiva el libro y comprueba que la web deja de mostrarlo.
5. Compara el catálogo web con la API.
6. Lee desde la API una categoría creada en la web.
7. Elimina todo lo que creó.

## Generar el APK de Android

La configuración está en `pyproject.toml`:

- identificador `website.libreapp.libreapp` y archivo `LibreApp.apk`, fijados con `bundle_id` y `artifact` para que cada compilación actualice la app instalada;
- versión `1.0.2`;
- permiso `INTERNET`;
- color de la pantalla de inicio.

La primera vez, Flet descarga Flutter, el JDK y el SDK de Android (unos 4 GB):

```bash
source .venv/bin/activate
flet build apk --yes
# Resultado: build/apk/LibreApp.apk
```

- El APK usa la API de producción (`config.PRODUCTION_API_URL`).
- El token se guarda en el almacén seguro de Android (Keystore) mediante `flet-secure-storage`.
- La tipografía Figtree va dentro del APK (`assets/fonts/`).
- Los gráficos usan `flet-charts`, que se empaqueta como extensión de Flutter.

### Características del APK actual

| Dato | Valor |
|---|---|
| Archivo | `build/apk/LibreApp.apk` (147 MB) |
| Identificador | `website.libreapp.libreapp` |
| Versión | `1.0.2` (código 3) |
| Android | 7.0 o superior (`minSdk` 24, `targetSdk` 36) |
| Arquitecturas | `arm64-v8a`, `armeabi-v7a` y `x86_64` en un único APK |
| Firma | Certificado de depuración de Android |

**Una arquitectura por APK.** `flet build apk --split-per-abi` genera un APK por arquitectura, mucho más pequeño. La mayoría de los teléfonos actuales usan `arm64-v8a`.

**Nueva versión.** Sube `version` en `pyproject.toml` y compila con un número de compilación mayor que el anterior, por ejemplo `flet build apk --yes --build-number 2`. Android solo acepta como actualización un APK con un número de compilación (`versionCode`) mayor.

**Firma.** El APK está firmado con la clave de depuración del equipo que lo compila (`~/.android/debug.keystore`):

- Sirve para instalarlo directamente, pero no para publicarlo en Google Play.
- Android solo actualiza la app si la nueva versión tiene la misma firma. Un APK compilado en otro equipo tendrá otra firma, y antes de instalarlo hay que desinstalar la versión anterior.

### Instalación en Android

**Por USB:**

1. En el teléfono, activa *Opciones de desarrollador* (pulsa 7 veces *Número de compilación*) y, dentro de ellas, *Depuración USB*.
2. Conecta el teléfono y acepta la huella del equipo.
3. Instala:

```bash
adb devices                              # el teléfono debe aparecer como «device»
adb install -r build/apk/LibreApp.apk    # -r actualiza conservando la sesión
```

**Sin cable:** copia `LibreApp.apk` al teléfono, ábrelo desde *Archivos* y permite instalar aplicaciones de esa fuente cuando Android lo pida.

**Distribución.** El APK no se versiona en Git: `*.apk` y `build/` están en `.gitignore`, y GitHub rechaza archivos de más de 100 MB. Se entrega por separado o se genera con `flet build apk`.

### Verificación en Android (2026-12-04)

**Teléfono real** (Samsung Galaxy SM-S938B, Android 17, `arm64-v8a`). La versión 1.0.0 se instaló por USB con `adb install -r`:

- La app se instala y se abre.
- Muestra la pantalla de inicio de sesión con la tipografía y el diseño de la web, en tema oscuro siguiendo el del sistema.
- No hay errores en `logcat`.
- «Probar conexión con el servidor» responde «Servidor disponible: respondió con 33 departamentos» desde `https://libreapp.website/api/v1`.

En el teléfono no se inició sesión durante la verificación.

Las versiones 1.0.1 y 1.0.2 se instalaron encima con `adb install -r`. Android las aceptó como actualizaciones (misma firma, códigos 2 y 3, una sola app instalada). La 1.0.1 arrancó sin errores en `logcat`.

**Emulador** (Android 15, API 35, Pixel 6), con una variante de prueba apuntada a una copia local del backend con almacenamiento S3 local. Recorrió el flujo completo sin errores en `logcat`:

- login de administrador;
- dashboard con los gráficos de barras, circular y de líneas;
- sesión restaurada tras cerrar y reabrir la app (token en el almacén seguro);
- tabla de libros;
- alta de un libro con portada elegida en el selector de archivos de Android;
- cierre de sesión con confirmación;
- login de lector con su menú;
- catálogo con portadas firmadas;
- solicitud de préstamo (queda `pending` con su evento `created`) y «Mis préstamos».

## Estructura del proyecto

```text
LibreApp-Mobile/
├── main.py                    # Punto de entrada: sesión, navegación y tema
├── config.py                  # URL de la API, timeout y claves de almacenamiento
├── models.py                  # Modelos según los Resources de la API
├── validators.py              # Validaciones locales de formularios
├── pyproject.toml             # Configuración de flet build (APK)
├── requirements.txt · requirements-dev.txt · pytest.ini
├── scripts/
│   ├── probar_autenticacion.py   # Login real por perfil (sin guardar credenciales)
│   └── probar_sincronizacion.py  # Sincronización web ↔ móvil con limpieza
├── tests/                     # Unitarias, integración, interfaz y flujo de sesión
├── services/
│   ├── api_client.py          # Cliente HTTP central, errores y traducción de mensajes
│   ├── messages.py            # Mensajes de la API en español
│   ├── pagination.py          # Descarga de todas las páginas de un listado
│   ├── auth_service.py · session_store.py
│   ├── books_service.py       # /books (con portada multipart)
│   ├── authors_service.py     # /authors
│   ├── categories_service.py  # /categories
│   ├── loans_service.py       # /loans, acciones e historial
│   ├── users_service.py       # /users (solo administrador)
│   ├── dashboard_service.py   # /resumen
│   └── departments_service.py # /departamentos
├── ui/
│   ├── theme.py · components.py   # Sistema visual de LibreApp Web
│   ├── widgets.py             # Tablas, formularios, filtros y gráficos reutilizables
│   ├── formatting.py          # Fechas y números en formato local
│   ├── navigation.py          # Secciones y menú por rol
│   └── screens/               # Una pantalla por módulo
└── assets/fonts/              # Figtree y su licencia OFL
```

### Capas de la app

- **Vista (`ui/`)**: pantallas y controles Flet. Nunca hacen HTTP directamente.
- **Servicios (`services/`)**: un servicio por entidad. Todos comparten un único `ApiClient`.
- **Modelos (`models.py`)**: dataclasses construidas a partir del JSON de la API.
- **`ApiClient`**: añade `Accept: application/json` y `Authorization: Bearer <token>`, y convierte cada error en una excepción con mensaje en español: `401` `UnauthorizedError`, `403` `ForbiddenError`, `404` `NotFoundError`, `409` `ConflictError`, `422` `ValidationError` (con errores por campo), `429` `TooManyRequestsError`, `503` `ServiceUnavailableError`, `5xx` `ServerError`, tiempo agotado `RequestTimeoutError` y sin conexión `ConnectionFailedError`.

## Indicaciones para el desarrollo

- No inventar rutas, campos ni respuestas: el contrato está en el backend (`routes/api.php`, Form Requests y Resources).
- Los mensajes de la interfaz se escriben en español. Los valores del contrato se mantienen tal cual (`pending`, `active`, `admin`, `reader`...).
- El backend es la autoridad para las reglas de negocio. La app muestra los errores que devuelve la API.
- Antes de hacer commit, revisa `git status` y no incluyas `.env`, tokens ni credenciales.
- Los mensajes de commit se escriben en español y en modo descriptivo.

## Contrato de la API

Contrato del backend en `main` (PR #7, desplegado en producción el 2026-12-04).

| Método | Ruta | Acceso |
|---|---|---|
| POST | `/login` | Público (5 intentos/minuto) |
| GET | `/departamentos` | Público |
| POST | `/logout` · GET `/me` · GET `/resumen` | Autenticado |
| GET | `/books` | Autenticado · filtros `search`, `category_id`, `author_id`, `active`, `available` · orden `sort`/`direction` |
| POST · GET/PATCH/DELETE `/books/{id}` | `/books` | Escritura `admin` · portada en multipart (`POST` + `_method=PATCH` al editar) · `cover_url` firmada por 60 min |
| GET · POST · GET/PATCH/DELETE `/authors/{id}` | `/authors` | Lectura autenticada · escritura `admin` · 409 si el autor tiene libros |
| GET · POST · GET/PATCH/DELETE `/categories/{id}` | `/categories` | Lectura autenticada · escritura `admin` · 409 si tiene libros |
| GET | `/users` | Solo `admin` (403 para el lector) |
| GET · POST | `/loans` | El lector solo ve los suyos · filtros `search`, `status`, `user_id`, `category_id`, `date_field` + `date_from`/`date_to` · orden |
| GET/PATCH/DELETE | `/loans/{id}` | `admin` o propietario · editar solo pendientes (409) |
| POST | `/loans/{id}/approve` · `/reject` · `/return` | `admin` |
| GET | `/loans/{id}/events` | `admin` o propietario · historial de estados |

### Notas del contrato

- **Fechas:** `loan_date`, `due_date` y `return_date` llegan como fecha-hora ISO (`AAAA-MM-DDT00:00:00.000000Z`).
- **Reglas de préstamo (422):** máximo 3 préstamos activos o vencidos (`errors.loan`), libro no disponible (`errors.book_id`) y solicitud ya procesada (`errors.loan`).
- **Conflictos (409):** editar un préstamo que no está pendiente, eliminar un préstamo que no está pendiente o rechazado, y eliminar una categoría, un autor o un libro con registros asociados.
- **Login inválido:** 422 solo con `message`; si faltan campos, también `errors` por campo.
- **Registro de usuarios:** solo existe en la web; la API no lo expone.
