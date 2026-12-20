#!/bin/bash
# Worker de Django-Q (tareas en segundo plano). Requiere ENABLE_CLUSTER=True en el .env.
# No corre tareas periódicas: esas son de reciplus-djangoninja (ver Q_CLUSTER en settings.py).
set -e
uv pip install --system -r ./requirements.project.txt
exec python manage.py qcluster
