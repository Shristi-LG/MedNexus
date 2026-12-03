#!/bin/sh
# Applies migrations and seeds reference data, then runs the given command.
# Set RUN_MIGRATIONS=0 for containers that share the image but must not migrate
# (Celery worker and beat, from Milestone 5).
set -e

if [ "${RUN_MIGRATIONS:-1}" = "1" ]; then
    flask db upgrade
    if [ "${SEED_DEMO:-0}" = "1" ]; then
        python -m scripts.seed --demo
    else
        python -m scripts.seed
    fi
fi

exec "$@"
