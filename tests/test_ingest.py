from datetime import datetime

from sqlalchemy import select

from app.ingest import first_review, sync_repository
from app.models import PullRequest


def ts(value: str) -> datetime:
    return datetime.fromisoformat(value)


def test_first_review_ignores_self_reviews_and_pending():
    reviews = [
        {"user": {"login": "bob"}, "state": "COMMENTED", "submitted_at": "2026-03-03T10:00:00Z"},
        {"user": {"login": "carol"}, "state": "PENDING", "submitted_at": None},
        {"user": {"login": "carol"}, "state": "APPROVED", "submitted_at": "2026-03-03T11:00:00Z"},
    ]
    assert first_review(reviews, author="bob") == (ts("2026-03-03T11:00:00Z"), 1)


def test_first_review_with_no_reviews():
    assert first_review([], author="alice") == (None, 0)


def test_sync_stores_all_pull_requests(session, github):
    assert sync_repository(session, github, "acme", "widgets") == 4
    numbers = session.scalars(select(PullRequest.number).order_by(PullRequest.number)).all()
    assert numbers == [1, 2, 3, 4]


def test_sync_is_idempotent(session, github):
    sync_repository(session, github, "acme", "widgets")
    sync_repository(session, github, "acme", "widgets")
    assert len(session.scalars(select(PullRequest)).all()) == 4
