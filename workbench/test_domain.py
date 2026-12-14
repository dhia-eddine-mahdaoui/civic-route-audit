from domain import analyse, parse, SAMPLE
import pytest


def test_cycle():
    r = analyse(SAMPLE)
    assert next(x for x in r["rows"] if x["id"] == "/housing")["finding"] == "Loop"
    assert "/housing" not in r["plan"]
    assert r["plan"]["/bins"] == "/waste/collections"


def test_french():
    r = analyse(SAMPLE)
    assert "Language" in next(x for x in r["rows"] if x["id"] == "/cy/bws")["finding"]


def test_jsonapi():
    r = parse(
        {
            "data": [
                {
                    "attributes": {
                        "path": {"alias": "/x"},
                        "body": {"value": "<p>Example</p>"},
                    }
                }
            ]
        }
    )
    assert r["/x"]["text"] == "Example"


def test_incomplete():
    with pytest.raises(ValueError):
        parse({"links": {"next": "another page"}})


def test_conflict():
    with pytest.raises(ValueError):
        analyse(SAMPLE | {"redirects": [["/start", "/a"], ["/start", "/b"]]})


def test_accessibility():
    assert (
        "link-name"
        in next(x for x in analyse(SAMPLE)["rows"] if x["id"] == "/library")["finding"]
    )


def test_d7():
    assert "/node/8" in parse("nid,language,title\n8,en,Title")


def test_semantic_reranking(monkeypatch):
    import semantic, numpy as np

    monkeypatch.setattr(
        semantic,
        "encode",
        lambda records: np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 0.0]]),
    )
    report = analyse(
        {
            "semantic": True,
            "before": [dict(path="/parking", title="Pay a parking penalty")],
            "after": [
                dict(path="/parking", title="Parking locations"),
                dict(path="/charges", title="Settle a fine"),
            ],
        }
    )
    assert report["rows"][0]["candidates"][0]["path"] == "/charges"


def test_ambiguity():
    r = analyse(
        {
            "before": [{"path": "/old", "title": "Council services"}],
            "after": [
                {"path": "/one", "title": "Council services"},
                {"path": "/two", "title": "Council services"},
            ],
        }
    )
    assert r["rows"][0]["uncertain"]
