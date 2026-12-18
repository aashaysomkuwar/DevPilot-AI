import os
import tempfile
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE_URL=os.getenv("TEST_DATABASE_URL", "sqlite:///" + str(Path(tmp.name) / "test.db")),
    REDIS_URL=os.getenv("TEST_REDIS_URL", ""),
    TASK_MODE="thread",
    APP_ENV="local",
    PUBLIC_URL="http://localhost:5173",
    MODEL_PROVIDER="offline",
    EMBEDDINGS="hash",
    GITHUB_CLIENT_ID="",
    GITHUB_CLIENT_SECRET="",
    SECRET_KEY="test-only-key-for-isolated-tests-000",
)
import pytest
from fastapi.testclient import TestClient

from app.db import Base, engine
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def schema():
    Base.metadata.create_all(engine)
    yield
    tmp.cleanup()


@pytest.fixture
def client():
    with TestClient(app, headers={"X-DevPilot": "1"}) as c:
        assert c.post("/api/session").status_code == 200
        yield c
        c.delete("/api/account")


@pytest.fixture
def repo(client):
    return "/api/repos/" + client.get("/api/repos").json()[0]["id"]
