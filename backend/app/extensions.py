"""Extension objects, created unbound and attached to the app in create_app()."""

import redis
from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from flask_smorest import Api
from flask_sqlalchemy import SQLAlchemy
from marshmallow import Schema, fields
from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Deterministic constraint names, so Alembic migrations can refer to them.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class Redis:
    """Holds one Redis client per app, created from REDIS_URL."""

    def init_app(self, app: Flask) -> None:
        app.extensions["redis"] = redis.Redis.from_url(
            app.config["REDIS_URL"], socket_connect_timeout=2, socket_timeout=2
        )

    @property
    def client(self) -> redis.Redis:
        from flask import current_app

        return current_app.extensions["redis"]


db = SQLAlchemy(model_class=Base)
migrate = Migrate()
jwt = JWTManager()
cors = CORS()
redis_store = Redis()
limiter = Limiter(key_func=get_remote_address)


class _ErrorBody(Schema):
    code = fields.Str(required=True, metadata={"example": "slot_taken"})
    message = fields.Str(required=True)
    details = fields.Dict(required=True)


class ErrorSchema(Schema):
    error = fields.Nested(_ErrorBody, required=True)


class MedNexusApi(Api):
    """flask-smorest Api that documents our error envelope instead of its own."""

    ERROR_SCHEMA = ErrorSchema

    def _register_error_handlers(self):  # our handlers are registered in app.errors
        pass


api = MedNexusApi()
