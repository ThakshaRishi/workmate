import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture()
def client(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import create_app
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}")
    return TestClient(app)
