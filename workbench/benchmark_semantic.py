"""Controlled wording changes. Run in workbench with ROUTE_MODEL set."""

from domain import analyse
import json
from pathlib import Path


def benchmark(content=False):
    before = [
        dict(path="/service-a", title="Rubbish collection dates"),
        dict(path="/service-b", title="Report a pothole"),
        dict(path="/service-c", title="Find a family doctor"),
    ]
    after = [
        dict(path="/bin", title="When will my household waste be picked up?"),
        dict(path="/road", title="Tell us about damage to a road"),
        dict(path="/clinic", title="Register with a local GP"),
        dict(path="/dates", title="School term dates"),
        dict(path="/report", title="Annual report"),
        dict(path="/family", title="Family activities for children"),
    ]
    if content:
        for p, t in zip(
            before,
            [
                "Recycling and general waste pickups on your street.",
                "Let the council know if the pavement is cracked or unsafe for drivers.",
                "Get an appointment with a medical practice near your home.",
            ],
        ):
            p["body"] = t
        for p, t in zip(
            after,
            [
                "Bin day lookup for your address and collection calendar.",
                "Use our online form to notify highways staff of broken asphalt.",
                "Choose a primary care physician and book a health consultation.",
                "Winter holiday timetable for pupils.",
                "Review the budget and accounts for the last financial year.",
                "Museum exhibits and weekend events.",
            ],
        ):
            p["body"] = t
    expected = ["/bin", "/road", "/clinic"]
    results = {}
    for mode in [False, True]:
        r = analyse({"before": before, "after": after, "semantic": mode})
        actual = [row["candidates"][0]["path"] for row in r["rows"]]
        results["hybrid" if mode else "lexical"] = {
            "top_choices": actual,
            "correct": sum(a == b for a, b in zip(actual, expected)),
        }
    return {
        "scope": "Three hand-written English paraphrases with distractors. Not a production benchmark.",
        "expected": expected,
        "results": results,
    }


if __name__ == "__main__":
    result = dict(titles_only=benchmark(), with_page_content=benchmark(True))
    Path("docs/semantic.json").write_text(json.dumps(result, indent=2))
    print(result)
