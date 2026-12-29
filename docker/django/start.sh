#!/bin/bash
# Arranque en servidor: WSGI con gunicorn. Este proyecto solo sirve /graphs (vistas y
# endpoints síncronos, sin websockets), así que no necesita ASGI.
set -e

# Instalar dependencias nuevas (las base ya vienen en la imagen)
uv pip install --system -r ./requirements.project.txt

# Las migraciones no van aquí: los modelos compartidos los migra reciplus-common.

# Con DEBUG=False WhiteNoise solo sirve lo que está en STATIC_ROOT
python manage.py collectstatic --noinput

# compose monta el .env como archivo (Django lo lee) pero no lo pasa al entorno del proceso:
# tomar de ahí GUNICORN_WORKERS/GUNICORN_TIMEOUT. Solo números; si faltan, valen los defaults.
if [ -f .env ]; then
    for kv in $(tr -d '\r' < .env | grep -E '^GUNICORN_(WORKERS|TIMEOUT)=[0-9]+$'); do
        export "$kv"
    done
fi

# Dependency Track: envía el SBOM en cada arranque. En segundo plano y sin tumbar el arranque:
# si falla, el comando avisa a Discord; sin variables DT_* solo imprime un aviso.
python manage.py check_vulnerabilities || true &

# exec: gunicorn queda como PID 1 y recibe el SIGTERM de docker stop
exec gunicorn djangoproject.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers "${GUNICORN_WORKERS:-2}" \
    --timeout "${GUNICORN_TIMEOUT:-60}" \
    --access-logfile -
