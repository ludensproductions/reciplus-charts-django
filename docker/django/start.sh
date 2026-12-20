#!/bin/bash
# Arranque en servidor: WSGI con gunicorn. Este proyecto solo sirve /graphs (vistas y
# endpoints síncronos, sin websockets), así que no necesita ASGI.
set -e

# Instalar dependencias nuevas (las base ya vienen en la imagen)
uv pip install --system -r ./requirements.project.txt

# Las migraciones no van aquí: los modelos compartidos los migra reciplus-common.

# Con DEBUG=False WhiteNoise solo sirve lo que está en STATIC_ROOT
python manage.py collectstatic --noinput

# exec: gunicorn queda como PID 1 y recibe el SIGTERM de docker stop
exec gunicorn djangoproject.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers "${GUNICORN_WORKERS:-2}" \
    --timeout "${GUNICORN_TIMEOUT:-60}" \
    --access-logfile -
