# LibreApp Mobile

Aplicación móvil y multiplataforma de **LibreApp — Biblioteca Virtual**, desarrollada con Python y Flet. Se conecta al backend Laravel mediante API REST y dispone de almacenamiento local SQLite para consultas y operaciones sin conexión.

- **Repositorio:** https://github.com/pablomedinasalda-blip/LibreApp-Mobile
- **Backend web/API:** https://github.com/pablomedinasalda-blip/LibreApp
- **Aplicación web:** https://libreapp.website
- **API de producción:** https://libreapp.website/api/v1

## Funcionalidades

- Inicio y cierre de sesión con Laravel Sanctum.
- Menús y permisos según el rol `admin` o `reader`.
- Dashboard, libros, autores, categorías, préstamos e historial, y departamentos.
- Búsqueda, filtros, ordenación y paginación.
- Solicitud, edición y seguimiento de préstamos según los permisos del usuario.
- Exportación del historial de préstamos a Excel y PDF.
- Caché local SQLite y cola de solicitudes pendientes para trabajar sin conexión.
- Sincronización automática al recuperar la conexión.
- Reporte controlado de errores de red y del servidor hacia el backend de monitoreo.

## Arquitectura

La aplicación móvil y la web son proyectos independientes. Ambas utilizan el mismo backend y las mismas reglas de negocio.

```text
LibreApp Mobile (Python + Flet)
  ├── ui/                 Pantallas y componentes
  ├── services/           API, SQLite, conectividad y sincronización
  └── Almacenamiento local SQLite
             │
             │ HTTPS + JSON / Bearer token
             ▼
LibreApp Web y API (Laravel 12)
  ├── API REST v1
  ├── API REST v2
  ├── Laravel Sanctum y políticas
  └── Base de datos de producción
```

La aplicación utiliza la API v1 para sus operaciones funcionales. La API v2 está publicada y documentada en el backend como una versión adicional del contrato; no reemplaza la v1.

## Tecnologías

| Tecnología | Uso |
|---|---|
| Python 3 | Lenguaje de programación |
| Flet | Interfaz multiplataforma y compilación Android |
| SQLite | Caché y almacenamiento local de operaciones pendientes |
| httpx | Cliente HTTP |
| flet-secure-storage | Almacenamiento seguro del token |
| pytest | Pruebas automatizadas |
| Laravel 12 + Sanctum | Backend y autenticación |
| Git y GitHub | Control de versiones |

## Requisitos previos

- Python 3.10 o superior (el proyecto se ha probado con Python 3.12).
- Git.
- Conexión a internet para instalar dependencias y acceder al backend.
- Para compilar APK: Flutter y Android SDK compatibles con la versión requerida por Flet. La primera compilación puede descargar herramientas adicionales.

## Instalación en Windows (PowerShell)

```powershell
git clone https://github.com/pablomedinasalda-blip/LibreApp-Mobile.git
Set-Location LibreApp-Mobile

py -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
```

Si PowerShell bloquea la activación del entorno virtual, se puede ejecutar:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Después, abrir una nueva terminal y activar el entorno virtual.

## Instalación en Linux

```bash
git clone https://github.com/pablomedinasalda-blip/LibreApp-Mobile.git
cd LibreApp-Mobile

python3 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Configuración y ejecución

Por defecto, la aplicación utiliza la API de producción:

```text
https://libreapp.website/api/v1
```

Para apuntar a un backend local, configurar `LIBREAPP_API_URL` antes de ejecutar.

**PowerShell:**

```powershell
$env:LIBREAPP_API_URL = "http://127.0.0.1:8000/api/v1"
python main.py
```

**Linux:**

```bash
export LIBREAPP_API_URL=http://127.0.0.1:8000/api/v1
python main.py
```

Para usar la API local con Docker, la dirección habitual es `http://127.0.0.1:8080/api/v1`.

## Autenticación y sesión

- El inicio de sesión solicita un token a `POST /login`.
- El token se almacena en el almacén seguro del dispositivo; no se guarda la contraseña.
- Al abrir la aplicación se valida la sesión con `GET /me`.
- Si una ruta protegida responde `401`, la aplicación informa que la sesión expiró, limpia la sesión local y vuelve a la pantalla de inicio de sesión sin cerrar la aplicación.
- Al cerrar sesión se solicita la revocación del token mediante `POST /logout` y se limpian los datos locales de sesión.

Las cuentas se administran desde la aplicación web. No se deben escribir contraseñas, tokens, claves privadas ni valores reales de configuración en el repositorio.

## Funcionamiento sin conexión (SQLite)

La aplicación utiliza SQLite en el dispositivo para conservar información previamente consultada y permitir determinadas operaciones sin conexión.

- Conserva datos locales de módulos consultados, incluyendo libros, categorías, autores, departamentos, dashboard y préstamos.
- Permite consultar información guardada localmente cuando no hay conexión.
- Las solicitudes de préstamo realizadas sin conexión se guardan como operaciones pendientes.
- Al recuperar internet, el servicio de sincronización procesa la cola y envía las operaciones a la API.
- Las solicitudes utilizan una clave de idempotencia para reducir el riesgo de duplicar operaciones durante reintentos.
- La aplicación informa el estado de conectividad y la última sincronización disponible.

**Alcance de la verificación:** se comprobó que una solicitud de préstamo creada sin conexión se sincroniza y aparece en la aplicación web al recuperar internet. En la prueba más reciente del APK instalado en un Motorola, la sesión y otras secciones siguieron disponibles sin internet, pero el catálogo de libros no mostró los registros. La consulta offline del catálogo queda como verificación pendiente en ese dispositivo; no se presenta como una prueba superada.

## Reportes Excel y PDF

Desde el módulo de préstamos se pueden exportar:

- **Excel:** historial de préstamos y hoja de resumen.
- **PDF:** reporte en formato A4 horizontal.

Los archivos se solicitan al backend mediante endpoints protegidos. Se aplican los filtros disponibles en el módulo, como texto, estado, categoría, libro y rango de fechas. Los lectores solo reciben sus propios registros; el administrador puede consultar según sus permisos.

Endpoints de producción:

```text
GET https://libreapp.website/api/v1/reports/loans/excel
GET https://libreapp.website/api/v1/reports/loans/pdf
```

## API y documentación

El backend conserva dos versiones:

| Versión | Base URL | Documentación |
|---|---|---|
| API v1 | `https://libreapp.website/api/v1` | [Scramble v1](https://libreapp.website/docs/api) |
| API v2 | `https://libreapp.website/api/v2` | [Scramble v2](https://libreapp.website/docs/api-v2) |

La aplicación móvil utiliza la API v1. La API v2 está disponible como contrato adicional y cuenta con documentación y pruebas independientes en Bruno.

## Monitoreo de errores

El cliente HTTP móvil informa eventos permitidos al backend mediante `POST /api/v1/mobile-errors` cuando existe una sesión autenticada. Se contemplan errores HTTP, red, tiempo de espera y errores inesperados.

El backend distribuye los registros a los canales configurados de Laravel, Better Stack y Sentry. La telemetría no incluye contraseñas ni tokens en el cuerpo del evento y un fallo al reportar no debe interrumpir la operación original.

Las pruebas automatizadas verifican el envío controlado de eventos, el uso de autenticación y que no se envíen datos sensibles. La recepción de un evento real de extremo a extremo en los servicios de producción queda pendiente de una comprobación específica.

## Pruebas automatizadas

Instalar dependencias de desarrollo:

```powershell
pip install -r requirements-dev.txt
```

Ejecutar las pruebas:

```powershell
python -m pytest -q
```

En la última ejecución registrada antes de preparar esta documentación, el resultado fue **30 pruebas aprobadas y 9 omitidas**. Las pruebas omitidas corresponden a casos que requieren condiciones o servicios externos específicos.

Validar cambios de texto y formato:

```powershell
git diff --check
```

## Compilar APK para Android

Con el entorno virtual activado y las herramientas Android instaladas:

```powershell
flet build apk
```

El archivo generado se encuentra en:

```text
build/apk/LibreApp.apk
```

La carpeta `build/` y los archivos APK no se versionan en Git. La APK de esta entrega se generó correctamente y se instaló en un teléfono Motorola.

### Instalar mediante USB

1. Conectar el teléfono desbloqueado al computador.
2. Seleccionar **Transferencia de archivos** en la notificación USB.
3. Copiar `build/apk/LibreApp.apk` al almacenamiento del teléfono.
4. Abrir el APK desde la aplicación Archivos y seguir la confirmación de instalación de Android.
5. Abrir LibreApp e iniciar sesión.

La instalación y el inicio de sesión se comprobaron en un Motorola. También se verificó online el catálogo, el detalle de libros y los préstamos.

## Estructura general

```text
LibreApp-Mobile/
├── main.py
├── config.py
├── models.py
├── validators.py
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
├── services/
│   ├── api_client.py
│   ├── auth_service.py
│   ├── books_service.py
│   ├── categories_service.py
│   ├── loans_service.py
│   └── ...
├── storage/              SQLite y persistencia local
├── tests/                Pruebas automatizadas
├── ui/                   Pantallas y componentes Flet
└── assets/
```

## Repositorios relacionados

- [LibreApp Web y API (Laravel)](https://github.com/pablomedinasalda-blip/LibreApp)
- [LibreApp Mobile (Python + Flet)](https://github.com/pablomedinasalda-blip/LibreApp-Mobile)

## Autor

**Juan Pablo Medina Saldarriaga**

Proyecto académico: **LibreApp — Biblioteca Virtual**
