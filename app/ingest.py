"""Pulls data from GitHub and stores it, so metrics can be computed with SQL."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.github_client import GitHubClient
from app.models import PullRequest, Repository


def parse_ts(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def first_review(reviews: list[dict[str, Any]], author: str) -> tuple[datetime | None, int]:
    """Earliest review by someone other than the author, and how many such reviews exist.

    Self-reviews and pending (unsubmitted) reviews are ignored.
    """
    submitted = [
        parse_ts(r["submitted_at"])
        for r in reviews
        if r.get("submitted_at")
        and r.get("state") != "PENDING"
        and (r.get("user") or {}).get("login") != author
    ]
    return (min(submitted) if submitted else None, len(submitted))


def get_or_create_repository(session: Session, owner: str, name: str) -> Repository:
    repo = session.scalar(
        select(Repository).where(Repository.owner == owner, Repository.name == name)
    )
    if repo is None:
        repo = Repository(owner=owner, name=name)
        session.add(repo)
        session.flush()
    return repo


def sync_repository(
    session: Session, client: GitHubClient, owner: str, name: str, limit: int = 50
) -> int:
    """Fetch the latest `limit` pull requests and upsert them. Returns how many were stored."""
    pulls = client.list_pull_requests(owner, name, limit=limit)
    repo = get_or_create_repository(session, owner, name)

    existing = {
        pr.number: pr
        for pr in session.scalars(select(PullRequest).where(PullRequest.repository_id == repo.id))
    }

    for raw in pulls:
        author = (raw.get("user") or {}).get("login", "ghost")
        reviews = client.list_reviews(owner, name, raw["number"])
        first_review_at, review_count = first_review(reviews, author)

        pr = existing.get(raw["number"]) or PullRequest(repository_id=repo.id, number=raw["number"])
        pr.title = raw["title"][:500]
        pr.author = author
        pr.state = raw["state"]
        pr.created_at = parse_ts(raw["created_at"])
        pr.closed_at = parse_ts(raw.get("closed_at"))
        pr.merged_at = parse_ts(raw.get("merged_at"))
        pr.first_review_at = first_review_at
        pr.review_count = review_count
        session.add(pr)

    repo.last_synced_at = datetime.now(UTC)
    session.commit()
    return len(pulls)
