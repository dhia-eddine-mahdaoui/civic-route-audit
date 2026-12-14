# Route Ledger

## Review a Drupal migration before changing public routes

An editor can compare two site inventories, trace the redirects that connect them, and open the source for every warning. The review identifies language changes, missing titles and descriptions, internal links to unresolved pages, redirect loops and new accessibility findings. Selecting a candidate creates a new run that can be compared with the previous one.

![Route Ledger review workspace](workbench/docs/workspace.png)

[Mobile view](workbench/docs/mobile.png) · [Integration results](workbench/docs/verification.json) · [Example input](workbench/sample.json) · [Workflow tests](workbench/test_flow.py)

## Start locally

Use Python 3.12 on Linux. The API and worker share a local SQLite database. Use a fresh, private workspace for each installation.

```bash
cd workbench
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m pytest -q
export REVIEW_KEY="$(openssl rand -hex 18)"
echo "$REVIEW_KEY"
python app.py sample
python app.py serve
```

Open http://127.0.0.1:8080 and sign in as reviewer with the generated key. Use at least 16 random ASCII characters per key. Set a different VIEW_KEY to enable a read-only viewer. Keep this behind localhost or an SSH tunnel. The roles use shared HTTP Basic credentials. This is a single-team reference deployment without individual identity management.

For Docker, set REVIEW_KEY and run `docker compose up --build` inside workbench. Visit http://127.0.0.1:8810. Compose gives the API and separate worker one persistent volume.

## Collect and compare

1. Run `vendor/bin/drush php:script /absolute/path/to/workbench/drush-export.php > before.json` from the Drupal project with an authorised, read-only account. The exporter reads published translations and available text fields. Drupal 7 uses the legacy node API. The modern branch was exercised on Drupal 11 with a bootstrapped Drupal kernel.
2. Export the new site the same way, or call `python collect.py https://www.gov.uk /student-finance --limit 1 --chrome /usr/bin/google-chrome > collected.json` for a public HTML snapshot. Use the returned after and redirects arrays, adding before to form the input object. Supply a sitemap path as a seed for simple URL sets. Collect only sites you have permission to inspect.
3. The importer accepts CSV, Drupal JSON:API node collections or the supplied export. Submit all pages together. Paths must be unique and languages must agree. A browser test on a static, network-isolated copy checks structural axe rules. It cannot verify real styling, scripted content or WCAG compliance.
4. Character n-gram TF-IDF and cosine similarity rank candidates in the same language. For English content the optional semantic mode blends 80% local MiniLM cosine similarity and 20% lexical similarity. The interface flags a top score below 0.50 or a gap below 0.08 for manual review. These are heuristics, not calibrated probabilities. No model suggestion is applied automatically. See the [controlled paraphrase test](workbench/docs/semantic.json), including failures on short titles. Download onnx/model_quantized.onnx and tokenizer.json from [Xenova all-MiniLM-L6-v2](https://huggingface.co/Xenova/all-MiniLM-L6-v2/tree/main). Place them under workbench/models/minilm as model.onnx and tokenizer.json respectively or set ROUTE_MODEL to an absolute directory. Run `python benchmark_semantic.py` from workbench. The model is installed in the SSH workspace. Inspect the destinations before accepting. Download the proposed mapping and dependency CSV. Production web servers are never modified.

The collector is an operator-only CLI. It follows same-origin public HTTPS URLs, checks robots rules, limits requests and rejects large responses. Keep it separate from untrusted URL submission. A subset inventory can produce unresolved-link warnings when the destination lies outside the selection.

## Test evidence

The Drupal 11 Umami test contained English and Spanish pages. Moving all 38 paths gave a clean baseline. Removing one destination, changing one language and blanking a title produced exactly three findings. The report also records separate public HTML snapshot checks.

## Review and recovery

Each input becomes a new queued run with a SHA-256 digest. A worker claims the run with an expiring lease and renews it during processing. The database rejects results from stale workers. Temporary failures have a three-attempt budget. Invalid input is retained for diagnosis. SQLite WAL is intended for one host.

The reviewer records a reason for acceptance or hold. Open exceptions and held rows prevent approval. Revision checks reject stale decisions. Reopen an approval to review it again. Replaying a prior input creates a linked run with an independent review history. It does not reverse external transactions. CSV files and domain artifacts are draft exports, accessible before approval. Uploaded inputs remain on local disk until the operator removes the workspace.

## Automation

Open /docs for OpenAPI. Send the X-Workspace header with value 1 on API writes. Use POST /api/jobs for a JSON document, GET /api/jobs/{key} for status and evidence, and POST /api/jobs/{key}/review for decisions. The CLI accepts `python app.py import path.json`, `list`, `show ID` and `worker`.

To use MCP over stdio set the working directory to workbench, use the virtual environment Python executable and arguments `app.py mcp`. The local process inherits access to the workspace. Use only trusted clients. It supports example, history, findings, compare_runs and inspect_data. The last tool executes domain analysis in memory. It never approves a run. The [MCP test](workbench/test_mcp.py) opens a real client session and exercises the tools.

## Deployment boundaries

Run this as a private local service. Expose only the loopback endpoint and use a trusted SSH tunnel for remote access. Do not put shared credentials on a public listener. Keep real identity data, financial records, keys, uploaded media, runtime databases and model weights out of version control. The worker stores original inputs and review notes. Use fictional records for demonstrations. The MCP process reads the same workspace as the API and must be run under a trusted OS account.

## Verification record

```json
{
  "source": "Drupal 11 demo_umami export with simulated path prefix and three injected changes",
  "sha256": "e1cc799b61663d0fefb7cd524d7d31256219dba7cef9d240aabfea951d33e1cd",
  "text_pages": 38,
  "languages": [
    "en",
    "es"
  ],
  "baseline": {
    "Source pages": 38,
    "Needs review": 0,
    "Direct redirects": 38,
    "Links inspected": 0
  },
  "changed": {
    "Source pages": 38,
    "Needs review": 3,
    "Direct redirects": 35,
    "Links inspected": 0
  },
  "detected": [
    "Language changed",
    "Missing title",
    "Missing destination"
  ],
  "static_checks": [
    {
      "path": "/apply-renew-passport",
      "http": 200,
      "axe": [
        "region"
      ]
    },
    {
      "path": "/student-finance",
      "http": 200,
      "axe": [
        "region"
      ]
    },
    {
      "path": "/contact-hmrc",
      "http": 200,
      "axe": [
        "region"
      ]
    }
  ],
  "note": "Static HTML snapshots from GOV.UK with scripts, network and styles disabled. Do not interpret findings as live-site failures."
}
```

Independent work sample by Dhia Eddine Mahdaoui. No access to an employer’s internal systems.
