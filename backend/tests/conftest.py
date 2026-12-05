import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database.base import Base
from app.database.seed import seed_database
from app.database.session import get_engine, get_session_factory, reset_engine
from app.main import app


@pytest.fixture(scope="session")
def test_db_url():
    tmp_dir = tempfile.mkdtemp(prefix="bondx_test_")
    db_path = Path(tmp_dir) / "test_bondx.db"
    url = f"sqlite:///{db_path.as_posix()}"
    reset_engine(url)
    Base.metadata.create_all(bind=get_engine())
    db = get_session_factory()()
    try:
        seed_database(db)
    finally:
        db.close()
    yield url
    get_engine().dispose()


@pytest.fixture()
def client(test_db_url):
    with TestClient(app) as c:
        yield c


def _login_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(client):
    return _login_headers(client, "admin@bondx.io", "Admin@BondX2026")


@pytest.fixture()
def quant_headers(client):
    return _login_headers(client, "quant@bondx.io", "Quant@BondX2026")


@pytest.fixture()
def viewer_headers(client):
    return _login_headers(client, "viewer@bondx.io", "Viewer@BondX2026")
