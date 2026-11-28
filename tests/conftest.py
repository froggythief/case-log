import os
import tempfile

_file = tempfile.NamedTemporaryFile(prefix="caselog-", suffix=".db", delete=False)
_file.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_file.name}"

import pytest
from fastapi.testclient import TestClient

from app.db import init_db, reset_local
from app.main import app


@pytest.fixture()
def client():
    init_db()
    reset_local()
    with TestClient(app) as test_client:
        yield test_client
