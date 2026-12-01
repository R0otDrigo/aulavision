import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    from app.api import storage

    monkeypatch.setattr(storage, "ROOMS", tmp_path / "rooms")
    from app.main import app

    return TestClient(app)
