"""API smoke and review-workflow tests on a throwaway SQLite file."""
import importlib
import os
import tempfile

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    tmp = tempfile.mkdtemp()
    os.environ["LL_DB_URL"] = f"sqlite:///{os.path.join(tmp, 'test.db')}"
    import app.main as main
    importlib.reload(main)
    with TestClient(main.app) as c:
        yield c
    os.environ.pop("LL_DB_URL", None)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_run_and_list(client):
    r = client.post("/api/engine/run").json()
    assert r["flags"] > 400 and r["created"] == r["flags"]
    page = client.get("/api/flags", params={"band": "critical", "limit": 5}).json()
    assert page["total"] > 0 and all(i["risk_band"] == "critical" for i in page["items"])
    one = client.get(f"/api/flags/{page['items'][0]['id']}").json()
    assert one["reasons"] and one["explanation"]


def test_review_lifecycle_and_rerun(client):
    fid = client.get("/api/flags", params={"rule_code": "DUP_EXACT_INVOICE", "limit": 1}).json()["items"][0]["id"]
    assert client.post(f"/api/flags/{fid}/status", json={"status": "closed_valid", "note": "Confirmed duplicate."}).status_code == 409
    a = client.post(f"/api/flags/{fid}/assign", json={"assignee": "Smt. Ananya Mishra"}).json()
    assert a["status"] == "in_review"
    assert client.post(f"/api/flags/{fid}/status", json={"status": "closed_valid", "note": "short"}).status_code == 422
    c = client.post(f"/api/flags/{fid}/status", json={"status": "closed_valid", "note": "Duplicate confirmed with the division."})
    assert c.status_code == 200 and c.json()["status"] == "closed_valid"
    assert client.post(f"/api/flags/{fid}/status", json={"status": "escalated"}).status_code == 409
    history = client.get(f"/api/flags/{fid}").json()["history"]
    assert [h["action"] for h in history] == ["assign", "status"]
    total = client.get("/api/flags").json()["total"]
    rerun = client.post("/api/engine/run").json()
    assert rerun["created"] == 0 and client.get("/api/flags").json()["total"] == total     # no duplicates
    assert client.get(f"/api/flags/{fid}").json()["status"] == "closed_valid"              # humans' decision kept


def test_stats(client):
    s = client.get("/api/stats").json()
    assert s["flags"] > 0 and set(s["by_band"]) <= {"medium", "high", "critical"}
