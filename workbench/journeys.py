"""Read an offline evidence bundle. No user-controlled network requests."""

import json


def analyse(batch: dict) -> dict:
    """Audit recorded service outcomes and manual accessibility evidence by build."""
    build = batch["build"]
    if not isinstance(build, str) or not build.strip():
        raise ValueError("Build identifier required")
    rows = []
    seen = set()
    for c in batch["journeys"]:
        path = c["entry"]
        trail = c["trail"]
        if path in seen or not path.startswith("/") or not trail or trail[0] != path:
            raise ValueError("Check entry route and redirect trail")
        seen.add(path)
        evidence = c.get("manual", {})
        checks = [
            (
                "Destination",
                c["status"] == 200
                and trail[-1] == c["expected"]
                and len(set(trail)) == len(trail),
                " → ".join(trail),
            ),
            (
                "Page language",
                bool(c["language"]) and c["language"] == c["expectedLanguage"],
                c["language"],
            ),
            ("Form present", c["form"] is True, c["service"]),
            (
                "Keyboard access",
                c["field"] in c["focus"]
                and c["submit"] in c["focus"]
                and c["focus"].index(c["field"]) < c["focus"].index(c["submit"]),
                " → ".join(c["focus"]),
            ),
            (
                "Error summary",
                bool(c["errorFocus"])
                and c["errorFocus"] == c.get("expectedErrorFocus", "error-summary"),
                c["errorFocus"],
            ),
            (
                "Confirmation",
                bool(c["confirmation"])
                and c["confirmation"] == c["expectedConfirmation"],
                c["confirmation"],
            ),
        ]
        details = [
            dict(step=k, status="Pass" if ok else "Failed", evidence=v)
            for k, ok, v in checks
        ]
        for key in ["Keyboard", "Screen reader"]:
            item = evidence.get(key, {})
            valid = (
                item.get("build") == build
                and all(
                    isinstance(item.get(k), str) and item[k].strip()
                    for k in ["tester", "notes", "environment"]
                )
                and item.get("result") in ["Pass", "Failed"]
            )
            details.append(
                dict(
                    step=key + " sign-off",
                    status=item["result"] if valid else "Pending",
                    evidence=" · ".join(
                        str(item[k]) for k in ["tester", "environment", "notes"]
                    )
                    if valid
                    else "Manual verification required for " + build,
                )
            )
        failures = [d for d in details if d["status"] == "Failed"]
        pending = [d for d in details if d["status"] == "Pending"]
        kind = "Blocked" if failures else "Pending" if pending else "Verified"
        rows.append(
            dict(
                id=path,
                subject=c["service"],
                issue=kind != "Verified",
                finding=kind,
                evidence=(
                    failures or pending or [{"step": "All recorded checks passed"}]
                )[0]["step"],
                checks=details,
                build=build,
            )
        )
    if not rows:
        raise ValueError("At least one service is required")
    return dict(
        rows=rows,
        metrics={
            "Services": len(rows),
            **{
                k: sum(r["finding"] == k for r in rows)
                for k in ["Blocked", "Pending", "Verified"]
            },
        },
    )


def run(batch, out):
    r = analyse(batch)
    (out / "release.json").write_text(
        json.dumps(
            dict(
                build=batch["build"],
                ready=not any(x["issue"] for x in r["rows"]),
                services=r["rows"],
            ),
            indent=2,
        )
    )
    return r
