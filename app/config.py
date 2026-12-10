import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    github_token: str | None
    github_api_url: str = "https://api.github.com"


def get_settings() -> Settings:
    return Settings(
        database_url=os.getenv("DATABASE_URL", "sqlite:///./pr_insights.db"),
        github_token=os.getenv("GITHUB_TOKEN") or None,
        github_api_url=os.getenv("GITHUB_API_URL", "https://api.github.com"),
    )
