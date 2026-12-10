"""Code review metrics for one repository."""

from datetime import datetime
from statistics import median

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import PullRequest, Repository
from app.schemas import AuthorStats, RepositoryMetrics


def _hours(start: datetime, end: datetime) -> float:
    return (end - start).total_seconds() / 3600


def _median_or_none(values: list[float]) -> float | None:
    return round(median(values), 1) if values else None


def repository_metrics(session: Session, repo: Repository, top: int = 5) -> RepositoryMetrics:
    is_merged = PullRequest.merged_at.is_not(None)
    counts = session.execute(
        select(
            func.count(PullRequest.id),
            func.sum(case((PullRequest.state == "open", 1), else_=0)),
            func.sum(case((is_merged, 1), else_=0)),
            func.sum(case(((PullRequest.state == "closed") & ~is_merged, 1), else_=0)),
            func.sum(case((is_merged & (PullRequest.review_count == 0), 1), else_=0)),
        ).where(PullRequest.repository_id == repo.id)
    ).one()
    total, open_, merged, closed_unmerged, unreviewed = (int(c or 0) for c in counts)

    timings = session.execute(
        select(PullRequest.created_at, PullRequest.merged_at, PullRequest.first_review_at).where(
            PullRequest.repository_id == repo.id
        )
    ).all()
    to_merge = [_hours(c, m) for c, m, _ in timings if m]
    to_review = [_hours(c, r) for c, _, r in timings if r]

    authors = session.execute(
        select(
            PullRequest.author,
            func.count(PullRequest.id).label("n"),
            func.sum(case((is_merged, 1), else_=0)),
        )
        .where(PullRequest.repository_id == repo.id)
        .group_by(PullRequest.author)
        .order_by(func.count(PullRequest.id).desc(), PullRequest.author)
        .limit(top)
    ).all()

    finished = merged + closed_unmerged
    return RepositoryMetrics(
        repository=repo.full_name,
        total_pull_requests=total,
        open=open_,
        merged=merged,
        closed_without_merge=closed_unmerged,
        merge_rate=round(merged / finished, 3) if finished else None,
        median_hours_to_merge=_median_or_none(to_merge),
        median_hours_to_first_review=_median_or_none(to_review),
        unreviewed_merges=unreviewed,
        top_authors=[
            AuthorStats(author=a, pull_requests=n, merged=int(m or 0)) for a, n, m in authors
        ],
    )
