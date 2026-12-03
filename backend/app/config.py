"""Settings for each environment, read from environment variables.

Pick one with APP_ENV (development, testing, production). Production refuses to start
while any secret still has its development default.
"""

import os
from datetime import timedelta

DEV_SECRET_KEY = "dev-secret-key-change-me"
DEV_JWT_SECRET_KEY = "dev-jwt-secret-key-change-me-0123456789"
DEV_DATABASE_URL = "postgresql+psycopg://mednexus:mednexus@localhost:5432/mednexus"
DEV_ADMIN_PASSWORD = "ChangeMe-Admin-123"


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def _csv(value: str | None) -> list[str]:
    return [item.strip() for item in (value or "").split(",") if item.strip()]


class Config:
    APP_ENV = "development"
    DEBUG = False
    TESTING = False

    SECRET_KEY = _env("SECRET_KEY", DEV_SECRET_KEY)

    SQLALCHEMY_DATABASE_URI = _env("DATABASE_URL", DEV_DATABASE_URL)
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    REDIS_URL = _env("REDIS_URL", "redis://localhost:6379/0")

    JWT_SECRET_KEY = _env("JWT_SECRET_KEY", DEV_JWT_SECRET_KEY)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=15)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=7)

    # Patients may cancel up to this long before the appointment starts.
    CANCELLATION_CUTOFF = timedelta(hours=int(_env("CANCELLATION_CUTOFF_HOURS", "2")))

    # Flask-Limiter: login attempts are limited per IP and per IP+email.
    RATELIMIT_STORAGE_URI = _env("RATELIMIT_STORAGE_URI") or _env(
        "REDIS_URL", "redis://localhost:6379/0"
    )
    RATELIMIT_HEADERS_ENABLED = True
    RATELIMIT_IN_MEMORY_FALLBACK_ENABLED = True  # keep limiting if Redis is down
    LOGIN_RATE_LIMIT = "5 per minute"  # per IP + email
    LOGIN_IP_RATE_LIMIT = "30 per minute"  # per IP, across emails

    CORS_ORIGINS = _csv(_env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"))

    BCRYPT_ROUNDS = 12

    # OpenAPI docs (flask-smorest): Swagger UI at /api/docs, spec at /api/openapi.json.
    API_TITLE = "MedNexus API"
    API_VERSION = "v1"
    OPENAPI_VERSION = "3.0.3"
    OPENAPI_URL_PREFIX = "/api"
    OPENAPI_JSON_PATH = "openapi.json"
    OPENAPI_SWAGGER_UI_PATH = "/docs"
    OPENAPI_SWAGGER_UI_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist/"
    API_SPEC_OPTIONS = {
        "info": {
            "description": "Hospital management API with record-level access control and "
            "an append-only audit log. Authenticate with `POST /api/v1/auth/login` and send "
            "the access token as a Bearer token."
        },
        "components": {
            "securitySchemes": {
                "bearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
            }
        },
        "security": [{"bearerAuth": []}],
    }

    MAIL_SERVER = _env("MAIL_SERVER", "localhost")
    MAIL_PORT = int(_env("MAIL_PORT", "1025"))
    MAIL_DEFAULT_SENDER = _env("MAIL_DEFAULT_SENDER", "MedNexus <no-reply@mednexus.local>")

    FIRST_ADMIN_EMAIL = _env("FIRST_ADMIN_EMAIL", "admin@mednexus.local")
    FIRST_ADMIN_PASSWORD = _env("FIRST_ADMIN_PASSWORD", DEV_ADMIN_PASSWORD)
    FIRST_ADMIN_NAME = _env("FIRST_ADMIN_NAME", "MedNexus Admin")

    @classmethod
    def validate(cls) -> None:
        """Raise if the configuration is unsafe for this environment."""


class DevelopmentConfig(Config):
    APP_ENV = "development"
    DEBUG = True


class TestingConfig(Config):
    APP_ENV = "testing"
    TESTING = True
    SQLALCHEMY_DATABASE_URI = _env(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://mednexus:mednexus@localhost:5432/mednexus_test",
    )
    BCRYPT_ROUNDS = 4  # fast hashing in tests
    RATELIMIT_STORAGE_URI = "memory://"  # reset before every test


class ProductionConfig(Config):
    APP_ENV = "production"

    @classmethod
    def validate(cls) -> None:
        problems = []
        if cls.SECRET_KEY == DEV_SECRET_KEY:
            problems.append("SECRET_KEY is not set")
        if cls.JWT_SECRET_KEY == DEV_JWT_SECRET_KEY:
            problems.append("JWT_SECRET_KEY is not set")
        elif len(cls.JWT_SECRET_KEY) < 32:
            problems.append("JWT_SECRET_KEY must be at least 32 characters")
        if cls.SQLALCHEMY_DATABASE_URI == DEV_DATABASE_URL:
            problems.append("DATABASE_URL is not set")
        if cls.FIRST_ADMIN_PASSWORD == DEV_ADMIN_PASSWORD:
            problems.append("FIRST_ADMIN_PASSWORD is not set")
        if problems:
            raise RuntimeError("Refusing to start in production: " + "; ".join(problems))


CONFIGS: dict[str, type[Config]] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(name: str | None = None) -> type[Config]:
    name = name or _env("APP_ENV") or _env("FLASK_ENV") or "development"
    try:
        return CONFIGS[name]
    except KeyError:
        raise RuntimeError(f"Unknown APP_ENV {name!r}; use one of {sorted(CONFIGS)}") from None
