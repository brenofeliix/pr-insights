from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RepositoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    owner: str
    name: str
    last_synced_at: datetime | None


class PullRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int
    title: str
    author: str
    state: str
    created_at: datetime
    merged_at: datetime | None
    first_review_at: datetime | None
    review_count: int


class SyncResult(BaseModel):
    repository: str
    pull_requests_synced: int


class AuthorStats(BaseModel):
    author: str
    pull_requests: int
    merged: int


class RepositoryMetrics(BaseModel):
    repository: str
    total_pull_requests: int
    open: int
    merged: int
    closed_without_merge: int
    merge_rate: float | None
    median_hours_to_merge: float | None
    median_hours_to_first_review: float | None
    unreviewed_merges: int
    top_authors: list[AuthorStats]
