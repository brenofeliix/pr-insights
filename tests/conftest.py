import json
import os
import re
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.github_client import GitHubClient
from app.main import app, get_github, get_session

FIXTURES = Path(__file__).parent / "fixtures"


def fake_github_handler(request: httpx.Request) -> httpx.Response:
    """Serves the JSON fixtures as if they came from api.github.com/repos/acme/widgets."""
    pulls = json.loads((FIXTURES / "pulls.json").read_text())
    reviews = json.loads((FIXTURES / "reviews.json").read_text())
    path = request.url.path

    if path == "/repos/acme/widgets/pulls":
        page = int(request.url.params.get("page", 1))
        per_page = int(request.url.params.get("per_page", 30))
        start = (page - 1) * per_page
        return httpx.Response(200, json=pulls[start : start + per_page])
    if match := re.fullmatch(r"/repos/acme/widgets/pulls/(\d+)/reviews", path):
        return httpx.Response(200, json=reviews[match.group(1)])
    return httpx.Response(404, json={"message": "Not Found"})


@pytest.fixture
def github() -> GitHubClient:
    transport = httpx.MockTransport(fake_github_handler)
    return GitHubClient(http=httpx.Client(transport=transport, base_url="https://api.github.test"))


@pytest.fixture
def session_factory():
    """In-memory SQLite by default; a real database when TEST_DATABASE_URL is set (used in CI)."""
    url = os.getenv("TEST_DATABASE_URL")
    if url:
        engine = create_engine(url)
    else:
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def session(session_factory):
    with session_factory() as s:
        yield s


@pytest.fixture
def client(session_factory, github):
    def override_session():
        with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_github] = lambda: github
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
