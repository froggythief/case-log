import os

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://caselog:caselog@127.0.0.1:5432/caselog_test",
)

import pytest
from fastapi.testclient import TestClient

from app.db import db, init_db
from app.main import app


@pytest.fixture()
def client():
    init_db()
    with db() as conn:
        conn.execute("TRUNCATE notes, cases RESTART IDENTITY CASCADE")
    with TestClient(app) as test_client:
        yield test_client
