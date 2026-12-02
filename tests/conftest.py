import os

# Keep tests hermetic: never load the real project .env (it contains the
# live OpenRouter key + model and would leak into Settings under test).
os.environ["JOBFLOW_ENV_FILE"] = os.devnull
# ...and never write resumes/exports/screenshots/agent_status.json into the
# real data/ folder.
import tempfile  # noqa: E402

os.environ["JOBFLOW_DATA_DIR"] = tempfile.mkdtemp(prefix="jobflow-test-data-")

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture()
def app(tmp_path):
    return create_app(database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}")


@pytest.fixture()
def client(app):
    with TestClient(app) as test_client:
        yield test_client
