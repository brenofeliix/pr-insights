from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import Base, make_engine, make_session_factory
from app.github_client import GitHubClient, GitHubError
from app.ingest import sync_repository
from app.metrics import repository_metrics
from app.models import PullRequest, Repository
from app.schemas import PullRequestOut, RepositoryMetrics, RepositoryOut, SyncResult

settings = get_settings()
engine = make_engine(settings.database_url)
SessionFactory = make_session_factory(engine)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(
    title="PR Insights",
    description="Ingests GitHub pull requests and reports code review metrics.",
    version="0.1.0",
    lifespan=lifespan,
)


def get_session() -> Iterator[Session]:
    session = SessionFactory()
    try:
        yield session
    finally:
        session.close()


def get_github() -> Iterator[GitHubClient]:
    client = GitHubClient(settings.github_api_url, settings.github_token)
    try:
        yield client
    finally:
        client.close()


SessionDep = Annotated[Session, Depends(get_session)]
GitHubDep = Annotated[GitHubClient, Depends(get_github)]


def _find_repo(session: Session, owner: str, name: str) -> Repository:
    repo = session.scalar(
        select(Repository).where(Repository.owner == owner, Repository.name == name)
    )
    if repo is None:
        raise HTTPException(404, f"{owner}/{name} has not been synced yet")
    return repo


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/repos/{owner}/{name}/sync", response_model=SyncResult)
def sync(
    owner: str,
    name: str,
    session: SessionDep,
    github: GitHubDep,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
) -> SyncResult:
    try:
        count = sync_repository(session, github, owner, name, limit=limit)
    except GitHubError as exc:
        status = 404 if exc.status_code == 404 else 502
        raise HTTPException(status, str(exc)) from exc
    return SyncResult(repository=f"{owner}/{name}", pull_requests_synced=count)


@app.get("/repos", response_model=list[RepositoryOut])
def list_repos(session: SessionDep) -> list[Repository]:
    return list(session.scalars(select(Repository).order_by(Repository.owner, Repository.name)))


@app.get("/repos/{owner}/{name}/pulls", response_model=list[PullRequestOut])
def list_pulls(
    owner: str,
    name: str,
    session: SessionDep,
    state: Annotated[str | None, Query(pattern="^(open|closed|merged)$")] = None,
    author: str | None = None,
) -> list[PullRequest]:
    repo = _find_repo(session, owner, name)
    query = select(PullRequest).where(PullRequest.repository_id == repo.id)
    if state == "merged":
        query = query.where(PullRequest.merged_at.is_not(None))
    elif state:
        query = query.where(PullRequest.state == state)
    if author:
        query = query.where(PullRequest.author == author)
    return list(session.scalars(query.order_by(PullRequest.number.desc())))


@app.get("/repos/{owner}/{name}/metrics", response_model=RepositoryMetrics)
def metrics(owner: str, name: str, session: SessionDep) -> RepositoryMetrics:
    return repository_metrics(session, _find_repo(session, owner, name))
