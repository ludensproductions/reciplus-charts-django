# reciplus-charts-django — Gráficas de Reciplus

Sirve la página de gráficas del doctor y del administrador en `/graphs`: resumen de citas y
cobros, pérdidas y ganancias por mes, ingresos por día y métodos de pago. Lee la misma base de datos
que [`reciplus-djangoninja`](../reciplus-djangoninja) (modelos de
[`reciplus-common`](../reciplus-common)) y no escribe en ella.

El front ([`reciplus-kotlin`](../reciplus-kotlin)) abre esta página: en web comparte la sesión con
la API; en Android, iOS y desktop usa un código de un solo uso.

## Contenido

- [Estructura](#estructura)
- [Cómo entra el usuario](#cómo-entra-el-usuario)
- [Correr con Docker (recomendado)](#correr-con-docker-recomendado)
- [Correr sin Docker](#correr-sin-docker)
- [Variables de entorno](#variables-de-entorno)
- [Pruebas](#pruebas)
- [Tareas en segundo plano](#tareas-en-segundo-plano)
- [Despliegue](#despliegue)

## Estructura

```
reciplus-charts-django/
├── djangoproject/        # settings, urls (todo bajo /graphs/), api.py, wsgi
├── apps/graphs/          # la app: vistas, endpoints, servicio de agregación, JS/CSS y pruebas
│   ├── service.py        # consultas (citas, pagos, reembolsos) por doctor y rango de fechas
│   ├── api_controller.py # GET /graphs/api/summary y /graphs/api/profits-and-losses
│   ├── auth_bridge*.py   # POST /graphs/api/exchange-code (JWT → código de un solo uso)
│   └── static/, templates/
├── apps/core/errors/     # códigos de error para los logs
├── utils/                # manejo de errores y logger JSON
├── docker/django/        # start.sh (gunicorn) y start-cluster.sh (worker de Django-Q)
├── apps/comun/, templates/, static/   # del template base; se conservan pero no están conectados
└── common/               # link a reciplus-common/django (no se commitea)
```

`apps/comun`, `templates/` y `static/` no están en `INSTALLED_APPS`, `TEMPLATES["DIRS"]` ni
`STATICFILES_DIRS`: no se cargan ni entran al `collectstatic`. Para volver a usarlos hay que
agregarlos ahí.

Rutas:

| Ruta | Qué es |
|---|---|
| `/graphs/` | Página de gráficas (403 sin sesión) |
| `/graphs/api/summary` | Resumen de citas y cobros (default: últimos 30 días) |
| `/graphs/api/profits-and-losses` | Depósitos, retiros y saldo por mes (default: últimos 12 meses) |
| `/graphs/api/exchange-code` | Cambia el JWT de la app por un código de un solo uso (30 s) |
| `/graphs/api/docs` | Swagger |
| `/graphs/admin/` | Admin de Django |

Los dos endpoints de datos aceptan `date_from` y `date_to` (`AAAA-MM-DD`). Un administrador ve toda la
plataforma; un doctor, solo lo suyo.

## Cómo entra el usuario

- **Web**: la API (`djangoninja`) crea la sesión de Django al iniciar sesión. Como los dos proyectos
  comparten `SECRET_KEY` y dominio de cookie, `/graphs/` ya la ve.
- **Android, iOS y desktop**: la app manda su JWT a `/graphs/api/exchange-code`, recibe un código y
  abre `/graphs/?code=<código>`. Aquí se canjea, se crea la sesión y se redirige a `/graphs/`. El
  código vive 30 segundos en Redis y solo sirve una vez.

## Correr con Docker (recomendado)

El compose de `reciplus-common` lo levanta junto con la API y la BD. Arranca cuando `djangoninja` ya
migró y está *healthy*; charts no migra nada:

```bash
cd ../reciplus-common
cp .env.example .env
cp ../reciplus-djangoninja/.env.example ../reciplus-djangoninja/.env
cp ../reciplus-charts-django/.env.example ../reciplus-charts-django/.env
docker compose up -d
# solo la primera vez, cuando djangoninja ya esté healthy (docker compose ps):
docker compose exec djangoninja sh -c "cd common/django/migrator && python manage.py seed_all"
```

Gráficas en `http://localhost:8090/graphs/` (entra desde la app; directo da 403).

Para tener datos que ver, llena al doctor de prueba con citas y pagos fake:

```bash
docker compose exec charts-django python manage.py seed_doctor_demo
```

## Correr sin Docker

Requisitos: [uv](https://docs.astral.sh/uv/getting-started/installation/), y la BD y Redis del
migrator de `reciplus-common` arriba (ver su README, *Opción B — Sin Docker*).

```bash
# 1. link common/ → reciplus-common/django (una vez, desde reciplus-common)
#    Windows: create-symlink-windows.bat   ·   Linux/Mac: ./create-symlink-unix.sh

# 2. entorno
cp .env.example .env
uv venv venv --python 3.13
. venv/bin/activate              # Windows: .\venv\Scripts\activate
uv pip install -r requirements.txt

# 3. correr (sin migrate: los modelos compartidos los migra reciplus-common)
python manage.py runserver 8090
```

## Variables de entorno

| Variable | Para qué |
|---|---|
| `SECRET_KEY` | **El mismo valor** que en `reciplus-djangoninja/.env` (sesión y JWT compartidos). |
| `SQL_*` | La misma BD `hl7_db` de la API. Con Docker se reemplaza sola. |
| `REDIS_*` | Guarda los códigos de intercambio. Con Docker se reemplaza solo. |
| `REDIS_PASS` | Contraseña de Redis, **obligatoria** (sin ella Django no arranca). Igual que en djangoninja. |
| `WEB_URL` | Hosts permitidos (`ALLOWED_HOSTS`/`CSRF_TRUSTED_ORIGINS`). |
| `CORS_ALLOWED_ORIGINS` | Origen del front web, para `exchange-code`. |
| `FRONTEND_URL` | A dónde lleva el botón "Volver". |
| `RECIPLUS_SESSION_COOKIE_DOMAIN` | Vacío en dev; `.reci.plus` en producción. |
| `DEVELOPMENT` | Activa el debug toolbar. `False` en producción. |
| `DEBUG` | `False` en producción. |
| `PROJECT_CODENAME`, `LOKI_*`, `DOCKER_PORT_OUT` | Logs (promtail) y los compose propios del repo. |
| `GUNICORN_WORKERS`, `GUNICORN_TIMEOUT` | Procesos y timeout de gunicorn en el servidor (2 y 60 s). En dev no se usan. |
| `ENABLE_CLUSTER`, `ENABLE_REDIS` | Django-Q, en `True` por defecto. `ENABLE_CLUSTER` lo activa; `ENABLE_REDIS` usa Redis como cola (en `False`, la BD). Ver [Tareas en segundo plano](#tareas-en-segundo-plano). |

## Pruebas

```bash
cd ../reciplus-common
docker compose exec charts-django sh -c "cd /app && PYTHONPATH=/app:/app/common python -m pytest apps/graphs/test_graphs.py --ds=djangoproject.settings -c /dev/null --rootdir=/app"
```

`apps/graphs/test_graphs.py` cubre el código de intercambio, los permisos por rol en `/graphs/` y los
endpoints de datos (una fecha inválida da 422, nunca 500). Usa los usuarios del seed y hace rollback.

> `tests/` (Playwright) viene del template base y prueba módulos que este proyecto ya no tiene.

## Tareas en segundo plano

Django-Q está conectado (`Q_CLUSTER` en `settings.py`), aunque hoy charts no encola ninguna
tarea. Para encolar una: `from django_q.tasks import async_task` y `async_task("modulo.funcion", ...)`.
El worker se levanta aparte:

```bash
docker compose exec charts-django python manage.py qcluster   # dev, desde reciplus-common
sh docker/django/start-cluster.sh                             # servidor
```

Charts comparte BD y Redis con djangoninja, por eso el cluster está aislado:

- Usa su propia cola (`reciplus_charts`), así que no toma las tareas de djangoninja.
- Tiene el scheduler apagado (`"scheduler": False`). Las tareas periódicas viven en la tabla
  compartida `django_q_schedule` y son de djangoninja; con el scheduler prendido, este worker
  también las correría y fallarían, porque ese código no existe aquí. Para que charts tenga sus
  propias tareas periódicas, hay que crearlas con `cluster="reciplus_charts"` y prender el
  scheduler.

## Vulnerabilidades (Dependency Track)

`python manage.py check_vulnerabilities` genera el SBOM de lo instalado y lo envía a Dependency Track. Llena
`DT_API_URL_EXTERNAL`, `DT_API_KEY`, `DT_PROJECT_UUID` y `DT_DISCORD_WEBHOOK_URL` en el `.env` y reconstruye la imagen.

`docker/django/start.sh` lo ejecuta en cada arranque. No se programa con Django-Q porque este proyecto tiene el
scheduler apagado (la tabla de tareas es de djangoninja). Para repetirlo cada 6 horas, agrega al cron del servidor:

```bash
0 */6 * * * cd /ruta/a/reciplus-common && docker compose -f compose.staging.yaml exec -T charts-django python manage.py check_vulnerabilities
```

## Despliegue

En el servidor se levanta con `reciplus-common/compose.staging.yaml` (en `127.0.0.1:CHARTS_PORT`, junto con Postgres, Redis y la API), que corre
`docker/django/start.sh`: instala dependencias con `uv`, corre `collectstatic` y arranca **gunicorn**
con `GUNICORN_WORKERS` y `GUNICORN_TIMEOUT` del `.env` (en el `.env.example`: 2 procesos y 60 s; si
faltan, `start.sh` usa esos mismos valores). Todo es síncrono, por eso no hace falta ASGI. Si charts llega a
encolar tareas, también hay que correr `docker/django/start-cluster.sh` (hoy el compose no lo
levanta).

En el `.env` de producción:

```ini
SECRET_KEY=<mismo valor que en reciplus-djangoninja>
RECIPLUS_SESSION_COOKIE_DOMAIN=.reci.plus   # con el punto
WEB_URL=https://reci.plus
CORS_ALLOWED_ORIGINS=https://reci.plus
FRONTEND_URL=https://reci.plus
DEBUG=False
DEVELOPMENT=False
# REDIS_PASS, SQL_HOST y REDIS_HOST los inyecta compose.staging.yaml (del .env de reciplus-common)
```

El reverse proxy (Pangolin/Newt) debe mandar `https://reci.plus/graphs*` a `127.0.0.1:CHARTS_PORT` **sin quitar
el prefijo** `/graphs`: estáticos, API y admin viven debajo de él.
