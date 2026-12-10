"""Thin client for the parts of the GitHub REST API this service needs."""

from typing import Any

import httpx


class GitHubError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


class GitHubClient:
    def __init__(
        self,
        base_url: str = "https://api.github.com",
        token: str | None = None,
        http: httpx.Client | None = None,
    ) -> None:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "pr-insights",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._http = http or httpx.Client(base_url=base_url, headers=headers, timeout=15.0)

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        response = self._http.get(path, params=params)
        if response.status_code == 404:
            raise GitHubError(404, f"Not found on GitHub: {path}")
        if response.status_code >= 400:
            raise GitHubError(response.status_code, f"GitHub API error {response.status_code}")
        return response.json()

    def list_pull_requests(self, owner: str, repo: str, limit: int = 50) -> list[dict[str, Any]]:
        """Most recent pull requests first, in any state, up to `limit`."""
        pulls: list[dict[str, Any]] = []
        page = 1
        per_page = min(limit, 100)
        while len(pulls) < limit:
            batch = self._get(
                f"/repos/{owner}/{repo}/pulls",
                params={
                    "state": "all",
                    "sort": "created",
                    "direction": "desc",
                    "per_page": per_page,
                    "page": page,
                },
            )
            if not batch:
                break
            pulls.extend(batch)
            if len(batch) < per_page:
                break
            page += 1
        return pulls[:limit]

    def list_reviews(self, owner: str, repo: str, number: int) -> list[dict[str, Any]]:
        return self._get(f"/repos/{owner}/{repo}/pulls/{number}/reviews", params={"per_page": 100})

    def close(self) -> None:
        self._http.close()
