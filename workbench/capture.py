"""Exercise an operator-owned, disposable fixture. No live service submissions."""

from pathlib import Path
import json, os, hashlib, sys
from playwright.sync_api import sync_playwright


def record(out):
    out.mkdir(parents=True, exist_ok=True)
    pages = json.loads(Path(__file__).with_name("journeys.json").read_text())
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROME") or None)
        for i, j in enumerate(pages["journeys"]):
            page = browser.new_page(service_workers="block")
            page.set_default_timeout(3500)
            from http.server import BaseHTTPRequestHandler, HTTPServer
            from threading import Thread

            trail = []

            class Handler(BaseHTTPRequestHandler):
                def do_GET(self):
                    path = self.path
                    if path == "/favicon.ico":
                        return self.send_error(404)
                    trail.append(path)

                    class Reply:
                        def fulfill(
                            _,
                            body="",
                            status=200,
                            headers=None,
                            content_type="text/html",
                        ):
                            self.send_response(status)
                            self.send_header("Content-Type", content_type)
                            for k, v in (headers or {}).items():
                                self.send_header(k, v)
                            self.end_headers()
                            self.wfile.write(body.encode())

                    route = Reply()
                    if path == j["entry"]:
                        return route.fulfill(
                            status=302,
                            headers={
                                "location": root
                                + ("/home" if i == 0 else j["expected"])
                            },
                        )
                    if path == "/home":
                        return route.fulfill(
                            content_type="text/html",
                            body='<html lang="en"><h1>Resident services</h1></html>',
                        )
                    return route.fulfill(
                        content_type="text/html",
                        body="""<html lang="en"><style>body{font:21px system-ui;margin:8%;color:#143337}button,input{padding:12px;font:inherit}button{background:#006d58;color:white}#error-summary{color:#a31b29}</style><h1>Resident services</h1><div id="error-summary" tabindex="-1" role="alert"></div><form><label>Postcode <input id="postcode"></label><button id="send">Continue</button></form><p id="done"></p><script>
                document.querySelector('form').onsubmit=e=>{e.preventDefault();let err=document.getElementById('error-summary');if(!postcode.value){err.textContent='Enter your postcode';FOCUS}else{err.textContent='';done.textContent='Request received'}} </script></html>""".replace(
                            "FOCUS", "err.focus()" if i != 1 else ""
                        ),
                    )

            srv = HTTPServer(("127.0.0.1", 0), Handler)
            root = "http://127.0.0.1:" + str(srv.server_port)
            Thread(target=srv.serve_forever, daemon=True).start()
            resp = page.goto(root + j["entry"])
            j.update(
                status=resp.status,
                language=page.locator("html").get_attribute("lang"),
                form=bool(page.locator("form").count()),
                focus=[],
                errorFocus="",
                confirmation="",
                trail=trail,
            )
            if j["form"]:
                for _ in range(2):
                    page.keyboard.press("Tab")
                    j["focus"].append(page.evaluate("document.activeElement.id"))
                page.keyboard.press("Enter")
                j["errorFocus"] = page.evaluate("document.activeElement.id")
                page.screenshot(path=out / f"{i}-validation.png")
                page.locator("#postcode").fill("TEST")
                page.keyboard.press("Enter")
                j["confirmation"] = page.locator("#done").inner_text()
            page.screenshot(path=out / f"{i}-end.png")
            page.close()
            srv.shutdown()
            srv.server_close()
        browser.close()
    pages["build"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]
    (out / "capture.json").write_text(json.dumps(pages, indent=2))
    return pages


if __name__ == "__main__":
    record(Path(sys.argv[1]))
