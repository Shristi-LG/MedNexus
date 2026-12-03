# syntax=docker/dockerfile:1

# ---- build: install the app and its dependencies into a virtualenv ----
FROM python:3.12-slim AS build
ENV PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
WORKDIR /build
COPY pyproject.toml ./
COPY app ./app
RUN --mount=type=cache,target=/root/.cache/pip pip install .

# ---- runtime: slim image, non-root user, no build tooling ----
FROM python:3.12-slim
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    FLASK_APP=wsgi
RUN useradd --create-home --uid 10001 mednexus
COPY --from=build /opt/venv /opt/venv
WORKDIR /srv
COPY --chown=mednexus:mednexus wsgi.py docker-entrypoint.sh ./
COPY --chown=mednexus:mednexus migrations ./migrations
COPY --chown=mednexus:mednexus scripts ./scripts
USER mednexus

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"]

ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-", "wsgi:app"]
