# Batch 2 — liveness and migration-aware readiness tests

from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import health
from app.main import app

client = TestClient(app)


class FakeResult:
    def scalar_one_or_none(self):
        return "a4d1f6c92e30"


class FakeConnection:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, statement):
        return FakeResult()


class FakeEngine:
    def connect(self):
        return FakeConnection()


class UnavailableEngine:
    def connect(self):
        raise SQLAlchemyError("database unavailable")


class UnmigratedEngine:
    def connect(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def execute(self, statement):
        class EmptyResult:
            def scalar_one_or_none(self):
                return None

        return EmptyResult()


def test_health_endpoint() -> None:
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_endpoint_when_database_is_migrated(monkeypatch) -> None:
    monkeypatch.setattr(
        health,
        "engine",
        FakeEngine(),
    )

    response = client.get("/readyz")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["migration"] == "applied"


def test_readiness_endpoint_when_database_is_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(
        health,
        "engine",
        UnavailableEngine(),
    )

    response = client.get("/readyz")

    assert response.status_code == 503


def test_readiness_endpoint_when_migrations_are_missing(monkeypatch) -> None:
    monkeypatch.setattr(
        health,
        "engine",
        UnmigratedEngine(),
    )

    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json()["detail"] == "database_migrations_not_applied"
