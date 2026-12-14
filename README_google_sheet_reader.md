# Google Sheet Reader — How It Works

Repo: `sisqodataclub/backend` (branch `main`)

This document explains the Google Sheets reader pipeline: what it does, how it was built, and every key, secret and tool it depends on.

---

## 1. What it does

A GitHub Actions workflow (`Read Google Sheet`) runs a Python script that:

1. Authenticates to Google as a service account.
2. Reads the metadata of one Google Spreadsheet (title, tabs, row/column counts).
3. Reads the cell values in range `A1:Z20`.
4. Writes the result to `sheet_read_result.txt`.
5. Uploads that file as a workflow artifact **and** commits it back to `main` so it can be read from the repo.

---

## 2. Files involved

| File | Purpose |
|---|---|
| `.github/workflows/read-sheet.yml` | The GitHub Actions workflow (trigger, install deps, run script, upload artifact, commit result back) |
| `seo/read_sheet.py` | The reader script (Sheets v4 REST API via `google-auth`) |
| `sheet_read_result.txt` | Output file produced by each run, committed back to `main` |
| `seo/append_sheets.py` | The original GSC benchmark pipeline this reader was modelled on (Sheets → SQLite) |
| `seo/sheet_ids.txt` | List of spreadsheet IDs used by the GSC pipeline |
| `seo/drive_probe.py` | Drive API probe used during setup |

---

## 3. How the workflow runs

yaml
on:
  workflow_dispatch:          # manual run from the Actions tab
  push:
    paths:
      - '.github/workflows/read-sheet.yml'   # any commit touching this file fires a run


Steps:

1. `actions/checkout@v4` — pull the repo.
2. `actions/setup-python@v5` — Python 3.11.
3. `pip install google-auth google-auth-httplib2 google-api-python-client`.
4. `python seo/read_sheet.py` with env `GCP_CREDENTIALS` injected from GitHub Secrets.
5. `actions/upload-artifact@v4` — uploads `sheet_read_result.txt` as artifact `sheet-read-result`.
6. Commit-back step — if the result file changed, commits it as `github-actions[bot]` with message `chore: update sheet_read_result.txt [skip ci]` and pushes to `main`.

The workflow needs `permissions: contents: write` so the bot can push the result back.

---

## 4. How the reader script works (`seo/read_sheet.py`)

- **Auth:** `google.oauth2.service_account.Credentials.from_service_account_info(json.loads($GCP_CREDENTIALS), scopes=[spreadsheets.readonly])`, wrapped in `google.auth.transport.requests.AuthorizedSession`.
- **Target sheet:** `SHEET_ID` env var, default `1VST_969TvgGP8xTETIsmcvdIy7ZzEH56Ivvg2hCcv8s`.
- **Range:** `SHEET_RANGE` env var, default `A1:Z20`.
- **Calls:**
  - `GET https://sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}` → metadata (title, tabs, grid sizes).
  - `GET https://sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}/values/{RANGE}` → cell values.
- **Output format:** plain text lines `SA_EMAIL`, `SHEET_ID`, `META_STATUS`, `TITLE`, `TAB ...`, `VALUES_STATUS`, `ROW_COUNT`, `ROW n: ...` — written to `sheet_read_result.txt` and printed to the log.

---

## 5. Keys, secrets and tokens

| Name | Where it lives | What it is | Used by |
|---|---|---|---|
| `GCP_CREDENTIALS` | GitHub repo secret on `sisqodataclub/backend` | Full JSON key of the Google service account (contains `client_email`, `private_key`, etc.) | `.github/workflows/read-sheet.yml` → `seo/read_sheet.py` |
| Google service account | Google Cloud project | Identity that has been granted read access to the target spreadsheet (share the sheet with the service account's `client_email`) | Sheets API calls |
| GitHub Actions token (`GITHUB_TOKEN`) | Automatic, provided by Actions | Used by the commit-back step to push `sheet_read_result.txt` to `main` (granted via `permissions: contents: write`) | Workflow step 6 |
| GitHub MCP token (agent-side) | Agent environment | Used by the assistant to read/write repo files via the GitHub API (authenticates as `sisqodataclub`) | Assistant operations, not the workflow |

**No secret values are stored in this document or in the repo.** The service-account JSON lives only in the GitHub secret `GCP_CREDENTIALS`.

---

## 6. How to trigger a run

- **Manual:** Actions tab → *Read Google Sheet* → *Run workflow*.
- **Automatic:** commit any change to `.github/workflows/read-sheet.yml` on `main` — the `push` path filter fires the workflow.

After a run, `sheet_read_result.txt` appears on `main` (committed by the bot) and as the `sheet-read-result` artifact on the run page.

---

## 7. How it was built (history)

1. The GSC pipeline (`seo/append_sheets.py`) already existed and proved the pattern: service account JSON in `GCP_CREDENTIALS`, `AuthorizedSession` against the Sheets v4 REST API.
2. The reader workflow `.github/workflows/read-sheet.yml` was created first, but it called `seo/read_sheet.py` which did not yet exist — so runs produced no result file.
3. `seo/read_sheet.py` was written, modelled directly on `append_sheets.py` (same credential resolution, same REST endpoints, read-only scope).
4. Artifact-upload and commit-back steps were added so the result lands in the repo, matching the GSC system.
5. A trivial comment was pushed to the workflow file to fire the push trigger; the run completed and `sheet_read_result.txt` landed on `main`.

---

## 8. Verification

A successful run shows in `sheet_read_result.txt`:


SA_EMAIL: <service account email>
SHEET_ID: 1VST_969TvgGP8xTETIsmcvdIy7ZzEH56Ivvg2hCcv8s
META_STATUS: 200
TITLE: BUSINESS PROCESS
TAB: ...
VALUES_STATUS: 200
ROW_COUNT: 19
ROW 0: ...


`META_STATUS: 200` and `VALUES_STATUS: 200` confirm the service account can read the sheet.
