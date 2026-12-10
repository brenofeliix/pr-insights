def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_metrics_before_sync_returns_404(client):
    response = client.get("/repos/acme/widgets/metrics")
    assert response.status_code == 404


def test_sync_unknown_repository_returns_404(client):
    response = client.post("/repos/acme/missing/sync")
    assert response.status_code == 404


def test_sync_then_list_repositories(client):
    response = client.post("/repos/acme/widgets/sync")
    assert response.status_code == 200
    assert response.json() == {"repository": "acme/widgets", "pull_requests_synced": 4}

    repos = client.get("/repos").json()
    assert [(r["owner"], r["name"]) for r in repos] == [("acme", "widgets")]
    assert repos[0]["last_synced_at"] is not None


def test_list_pulls_filters(client):
    client.post("/repos/acme/widgets/sync")

    merged = client.get("/repos/acme/widgets/pulls", params={"state": "merged"}).json()
    assert [p["number"] for p in merged] == [3, 1]

    by_alice = client.get("/repos/acme/widgets/pulls", params={"author": "alice"}).json()
    assert [p["number"] for p in by_alice] == [4, 2, 1]

    invalid = client.get("/repos/acme/widgets/pulls", params={"state": "draft"})
    assert invalid.status_code == 422


def test_metrics(client):
    client.post("/repos/acme/widgets/sync")
    m = client.get("/repos/acme/widgets/metrics").json()

    assert m["total_pull_requests"] == 4
    assert (m["open"], m["merged"], m["closed_without_merge"]) == (1, 2, 1)
    assert m["merge_rate"] == 0.667
    assert m["median_hours_to_merge"] == 18.0  # 12h and 24h
    assert m["median_hours_to_first_review"] == 3.0  # 2h and 4h; self-review ignored
    assert m["unreviewed_merges"] == 1  # PR #1 was merged with no review
    assert m["top_authors"][0] == {"author": "alice", "pull_requests": 3, "merged": 1}
