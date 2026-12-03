import pytest

from app.config import ProductionConfig, get_config


def test_production_refuses_default_secrets():
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        ProductionConfig.validate()


def test_production_accepts_real_secrets(monkeypatch):
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "s" * 40)
    monkeypatch.setattr(ProductionConfig, "JWT_SECRET_KEY", "j" * 40)
    monkeypatch.setattr(ProductionConfig, "SQLALCHEMY_DATABASE_URI", "postgresql+psycopg://x")
    monkeypatch.setattr(ProductionConfig, "FIRST_ADMIN_PASSWORD", "a-real-password")
    ProductionConfig.validate()


def test_short_jwt_secret_refused_in_production(monkeypatch):
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "s" * 40)
    monkeypatch.setattr(ProductionConfig, "JWT_SECRET_KEY", "short")
    with pytest.raises(RuntimeError, match="at least 32"):
        ProductionConfig.validate()


def test_unknown_environment_rejected():
    with pytest.raises(RuntimeError, match="Unknown APP_ENV"):
        get_config("staging")
