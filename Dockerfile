FROM issirmax/django:5.2-3.13-3.0

# Setup project's workdir and own requirements, and then copy
# uv desde su imagen oficial (misma versión que requirements.project.txt)
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /uvx /bin/

WORKDIR /app
COPY requirements.project.txt .
RUN uv pip install --system --no-cache -r requirements.project.txt
COPY . .

# Expose port 8000
EXPOSE 8000
