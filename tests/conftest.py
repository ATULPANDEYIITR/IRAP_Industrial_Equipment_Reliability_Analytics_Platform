from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from irap.main import create_app


@pytest.fixture
def app(tmp_path: Path):
    return create_app(database_path=tmp_path / "test-irap.db", seed_demo=True)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client
