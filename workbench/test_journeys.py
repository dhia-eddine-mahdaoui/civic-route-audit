import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
import store, app, journeys


@pytest.fixture
def sample(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    monkeypatch.setenv("REVIEW_KEY", "test-review-password")
    monkeypatch.setenv("VIEW_KEY", "test-view-password")
    return json.loads(Path("journeys.json").read_text())


def save(data):
    k = store.submit({"journeys": data})
    assert store.work()
    r = store.read(k, True)
    assert r["state"] == "review", r["error"]
    return r


def test_authenticated_round_trip(sample):
    client = TestClient(app.api)
    assert client.get("/api/journeys").status_code == 401
    url = "/api/journeys"
    auth = ("reviewer", "test-review-password")
    headers = {"X-Workspace": "1"}
    assert client.post(url, json=sample, auth=auth).status_code == 403
    assert (
        client.post(
            url, json=sample, auth=("viewer", "test-view-password"), headers=headers
        ).status_code
        == 403
    )
    key = client.post(url, json=sample, auth=auth, headers=headers).json()["id"]
    store.work()
    assert client.get("/api/jobs", auth=auth).json()["jobs"][0]["id"] == key
    r = store.read(key)
    assert r["state"] == "review"
    first = r["result"]["rows"][0]["id"]
    store.decide(key, "reviewer", 0, "hold", first, "Check evidence")
    with pytest.raises(ValueError):
        store.decide(key, "reviewer", 0, "accept", first, "Race")
    with pytest.raises(ValueError):
        store.decide(key, "reviewer", 1, "approve")
    assert client.get("/api/jobs/" + key + "/rows.csv", auth=auth).status_code == 200


def test_pure_analysis_matches_worker(sample):
    assert journeys.analyse(sample)["rows"] == save(sample)["result"]["rows"]


def test_cannot_waive_failed_journey(sample):
    j = save(sample)
    assert j["result"]["metrics"] == dict(Services=3, Blocked=2, Pending=1, Verified=0)
    with pytest.raises(ValueError, match="fresh"):
        store.decide(j["id"], "reviewer", 0, "approve")


def test_evidence_bound_to_build(sample):
    sample["journeys"] = sample["journeys"][2:]
    c = sample["journeys"][0]
    c["manual"] = {
        k: dict(
            result="Pass",
            tester="QA",
            notes="Complete",
            environment="NVDA",
            build=sample["build"],
        )
        for k in ["Keyboard", "Screen reader"]
    }
    r = save(sample)
    store.decide(r["id"], "reviewer", 0, "approve")
    assert journeys.analyse(sample | {"build": "next"})["metrics"]["Pending"] == 1


def test_loop_even_with_correct_final_page(sample):
    c = sample["journeys"][2]
    c["trail"] *= 2
    assert journeys.analyse(sample)["rows"][2]["evidence"] == "Destination"
