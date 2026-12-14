"""Operator CLI for explicitly authorised public sites. No remote URL input via the API."""

import argparse, ipaddress, socket, json, time
from urllib.parse import urljoin, urlsplit
import httpx
from bs4 import BeautifulSoup
from pathlib import Path
from urllib.robotparser import RobotFileParser


def collect(base, seeds, limit, axe):
    origin = urlsplit(base)

    def allowed(u):
        p = urlsplit(u)
        return (
            p.scheme == "https"
            and p.netloc == origin.netloc
            and not p.username
            and not p.query
            and not p.fragment
        )

    if (
        not allowed(base)
        or origin.port not in (443, None)
        or any(
            not ipaddress.ip_address(a[4][0]).is_global
            for a in socket.getaddrinfo(origin.hostname, 443)
        )
    ):
        raise ValueError("Public HTTPS origin required")
    c = httpx.Client(
        timeout=15, trust_env=False, headers={"User-Agent": "RouteLedger/3.0"}
    )
    robots = RobotFileParser()
    r = c.get(urljoin(base, "/robots.txt"))
    if r.status_code not in (200, 404):
        raise ValueError("Unable to verify robots policy")
    robots.parse(r.text.splitlines() if r.status_code == 200 else [])
    pending = [urljoin(base, x) for x in seeds]
    seen = set()
    pages = []
    redirects = []
    if axe:
        from playwright.sync_api import sync_playwright

        pw = sync_playwright().start()
        browser = pw.chromium.launch(executable_path=axe)
        tab = browser.new_page(java_script_enabled=True, service_workers="block")
        tab.route("**/*", lambda route: route.abort())
    while pending and len(seen) < limit:
        u = pending.pop(0)
        if u in seen or not allowed(u) or not robots.can_fetch("RouteLedger", u):
            continue
        seen.add(u)
        time.sleep(max(0.4, robots.crawl_delay("RouteLedger") or 0))
        with c.stream("GET", u) as res:
            chunks = []
            size = 0
            for chunk in res.iter_bytes():
                size += len(chunk)
                if size > 4_000_000:
                    raise ValueError("Page too large " + u)
                chunks.append(chunk)
            raw = b"".join(chunks)
        p = urlsplit(u).path or "/"
        if res.is_redirect:
            dest = urljoin(u, res.headers["location"])
            if allowed(dest):
                redirects.append([p, urlsplit(dest).path])
                pending.append(dest)
            continue
        if b"<urlset" in raw[:500]:
            pending.extend(n.text for n in BeautifulSoup(raw, "xml").find_all("loc"))
            continue
        soup = BeautifulSoup(raw, "html.parser")
        for tag in soup.select("script,iframe,object,embed,meta[http-equiv]"):
            tag.decompose()
        for tag in soup.find_all(True):
            for attr in list(tag.attrs):
                if attr.lower().startswith("on"):
                    del tag[attr]
        issues = []
        if axe:
            # Audit a static snapshot with network access disabled.
            tab.goto("about:blank")
            tab.set_content(
                """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">"""
                + str(soup)
            )
            tab.evaluate(Path("web/axe.min.js").read_text() + "\n;void 0")
            issues = tab.evaluate("async()=> (await axe.run()).violations.map(x=>x.id)")
        pages.append(
            dict(
                path=p,
                http=res.status_code,
                title=soup.title.get_text(strip=True) if soup.title else "",
                body=str(soup.find("main") or soup.body or soup)[:100000],
                canonical=(soup.select_one("link[rel=canonical]") or {}).get("href"),
                description=(soup.select_one("meta[name=description]") or {}).get(
                    "content", ""
                ),
                langcode=(soup.html or {}).get("lang", "en"),
                axe=issues,
            )
        )
        pending.extend(urljoin(u, a["href"]) for a in soup.select('a[href^="/"]')[:150])
    if axe:
        browser.close()
        pw.stop()
    return {"after": pages, "redirects": redirects}


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("origin")
    a.add_argument("paths", nargs="+")
    a.add_argument("--limit", type=int, default=20)
    a.add_argument("--chrome")
    args = a.parse_args()
    print(
        json.dumps(collect(args.origin, args.paths, min(500, args.limit), args.chrome))
    )
