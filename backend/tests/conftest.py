import os
import tempfile

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

_test_db, _test_db_path = tempfile.mkstemp(suffix=".db")
os.close(_test_db)

os.environ["DATABASE_URL"] = f"sqlite:///{_test_db_path}"
os.environ["DEBUG"] = "true"
os.environ["AI_PROVIDER"] = "mock"
os.environ["VOICE_STT_PROVIDER"] = "mock"
os.environ["VOICE_TTS_PROVIDER"] = "mock"

from app.core.config import get_settings

get_settings.cache_clear()

from app.application import create_app  # noqa: E402


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_token(client: TestClient) -> str:
    """Fixture to get an authentication token."""
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "admin"},
    )
    assert response.status_code == 200
    data = response.json()
    return data["access_token"]


@pytest.fixture
def auth_headers(auth_token: str) -> dict:
    """Fixture to get authentication headers."""
    return {"Authorization": f"Bearer {auth_token}"}


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_db() -> None:
    yield
    try:
        if os.path.exists(_test_db_path):
            os.remove(_test_db_path)
    except OSError:
        pass
