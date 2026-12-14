"""Content-aware migration review. Only the separate collector performs HTTP requests."""

import csv, io, json, urllib.parse as url
from pathlib import Path
from bs4 import BeautifulSoup
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

NAME = "Route Ledger"
SAMPLE = json.loads(Path(__file__).with_name("sample.json").read_text())


def path(value):
    p = url.urlsplit(value)
    if (
        p.scheme
        or p.netloc
        or not p.path.startswith("/")
        or ".." in url.unquote(p.path).split("/")
        or any(ch in value for ch in "\r\n\\")
    ):
        raise ValueError("Expected a local path: " + value)
    return p.path.rstrip("/") or "/"


def parse(raw):
    if isinstance(raw, str):
        if raw.lstrip().startswith(("{", "[")):
            raw = json.loads(raw)
        else:
            raw = list(csv.DictReader(io.StringIO(raw.lstrip("\ufeff"))))
    if isinstance(raw, dict):
        if raw.get("links", {}).get("next"):
            raise ValueError("Incomplete JSON:API page. Collect all pages first.")
        raw = raw["data"]
    pages = {}
    for item in raw:
        a = item.get("attributes", item)
        alias = a.get("path") or a.get("alias")
        if isinstance(alias, dict):
            alias = alias.get("alias")
        p = path(
            alias
            or "/node/" + str(a["nid"] if "nid" in a else a["drupal_internal__nid"])
        )
        if p in pages:
            raise ValueError("Duplicate path " + p)
        body = a.get("body", "")
        soup = BeautifulSoup(
            body.get("value", "") if isinstance(body, dict) else body or "",
            "html.parser",
        )
        links = sorted(
            {
                path(h["href"])
                for h in soup.select('a[href^="/"]')
                if not h["href"].startswith("//")
            }
        )
        pages[p] = {
            "title": a.get("title", ""),
            "lang": a.get("langcode", a.get("language", "en")),
            "text": soup.get_text(" ", strip=True)[:15000],
            "links": links,
            "status": int(a.get("http", 200)),
            "canonical": a.get("canonical"),
            "axe": a.get("axe", []),
            "description": a.get("description", ""),
        }
    if not 0 < len(pages) <= 5000:
        raise ValueError("Supply 1–5000 pages")
    return pages


def analyse(data):
    old, new = map(parse, (data["before"], data["after"]))
    targets = list(new)
    rules = data.get("redirects", [])
    if isinstance(rules, str):
        rules = list(csv.reader(io.StringIO(rules)))
    mapping = {}
    for a, b in rules:
        a, b = path(a), path(b)
        if a in mapping or a in new:
            raise ValueError("Duplicate source or existing destination " + a)
        mapping[a] = b

    def resolve(p):
        trail = [p]
        while p in mapping:
            p = mapping[p]
            if p in trail:
                return trail + [p], "Loop"
            if len(trail) >= 100:
                return trail, "Excessive chain"
            trail.append(p)
        return trail, "" if p in new and 200 <= new[p][
            "status"
        ] < 300 else "Missing destination"

    records = list(old.items()) + list(new.items())
    vectors = TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), max_features=45000
    ).fit_transform(
        [("path " + k + " " + r["title"] + " ") * 2 + r["text"] for k, r in records]
    )
    semantic = None
    if data.get("semantic"):
        from semantic import encode

        semantic = encode(records)
    rows = []
    edges = []
    plan = {}
    for idx, (p, page) in enumerate(old.items()):
        trail, error = resolve(p)
        dest = trail[-1]
        issues = [error] if error else []
        scores = cosine_similarity(vectors[idx], vectors[len(old) :])[0]
        if semantic is not None and page["lang"].lower().split("-")[0] == "en":
            scores = 0.2 * scores + 0.8 * (semantic[len(old) :] @ semantic[idx])
        best = sorted(
            (
                (round(float(scores[j]), 3), q)
                for j, q in enumerate(targets)
                if new[q]["lang"] == page["lang"] and new[q]["status"] == 200
            ),
            reverse=True,
        )[:3]
        uncertain = (
            not best
            or best[0][0] < 0.5
            or (len(best) > 1 and best[0][0] - best[1][0] < 0.08)
        )
        if not error:
            target = new[dest]
            if target["lang"] != page["lang"]:
                issues.append("Language changed")
            if page["title"] and not target["title"]:
                issues.append("Missing title")
            if page["description"] and not target["description"]:
                issues.append("Description lost")
            if target["canonical"] and url.urlsplit(target["canonical"]).path != dest:
                issues.append("Canonical mismatch")
            if page["text"] and len(target["text"]) < 0.5 * len(page["text"]):
                issues.append("Content loss")
            if page["text"] and target["text"] and scores[targets.index(dest)] < 0.18:
                issues.append("Low content similarity")
            for link in target["links"]:
                chain, broken = resolve(link)
                edges.append([dest, link, chain[-1], broken])
                if broken:
                    issues.append("Unresolved link " + link)
            for rule in set(target["axe"]) - set(page["axe"]):
                issues.append("New accessibility violation " + rule)
            if not issues and dest != p:
                plan[p] = dest
            if len(trail) > 2:
                issues.append("Shorten chain")
        rows.append(
            dict(
                id=p,
                subject=p,
                finding=" · ".join(issues) or "Verified",
                issue=bool(issues),
                evidence=" → ".join(trail),
                uncertain=uncertain,
                candidates=[{"path": q, "score": score} for score, q in best],
                trail=trail,
            )
        )
    return {
        "rows": rows,
        "plan": plan,
        "edges": edges,
        "metrics": {
            "Source pages": len(old),
            "Needs review": sum(r["issue"] for r in rows),
            "Direct redirects": len(plan),
            "Links inspected": len(edges),
        },
    }


def process(data, out):
    report = analyse(data)
    for name, header, rows in [
        ("redirects", ["source", "destination"], report["plan"].items()),
        ("dependencies", ["page", "link", "resolved", "problem"], report["edges"]),
    ]:
        with (out / (name + ".csv")).open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
    (out / "redirects.json").write_text(json.dumps(report["plan"], indent=2))
    return report


def inspect_data(
    before: list[dict],
    after: list[dict],
    redirects: list[list[str]],
    semantic: bool = False,
) -> dict:
    """Rank same-language replacement pages, trace redirects and identify SEO losses."""
    return analyse(
        dict(before=before, after=after, redirects=redirects, semantic=semantic)
    )
