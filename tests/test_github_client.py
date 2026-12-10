import httpx
import pytest

from app.github_client import GitHubClient, GitHubError


def test_list_pull_requests_respects_limit(github):
    pulls = github.list_pull_requests("acme", "widgets", limit=2)
    assert [p["number"] for p in pulls] == [4, 3]


def test_pagination_reads_every_page():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        calls.append(page)
        data = [{"number": n} for n in range(100)] if page < 3 else [{"number": 999}]
        return httpx.Response(200, json=data)

    client = GitHubClient(
        http=httpx.Client(transport=httpx.MockTransport(handler), base_url="https://x")
    )
    pulls = client.list_pull_requests("o", "r", limit=500)
    assert len(pulls) == 201
    assert calls == [1, 2, 3]


def test_unknown_repository_raises_404(github):
    with pytest.raises(GitHubError) as exc:
        github.list_pull_requests("acme", "missing")
    assert exc.value.status_code == 404
