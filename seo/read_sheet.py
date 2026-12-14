#!/usr/bin/env python3
"""Read the configured Google Sheet and write sheet_read_result.txt.

Modeled on seo/append_sheets.py (the working GSC pipeline):
  - google-auth AuthorizedSession against the Sheets v4 REST API
  - credentials resolved from $GCP_CREDENTIALS (JSON string)

Reads ALL tabs of the spreadsheet: after fetching metadata it loops over
every tab title and pulls '<tab title>'!A1:Z1000, emitting a per-tab block:
  TAB_VALUES_START: <tab title>
  TAB_ROW_COUNT: <n>
  TAB_ROW 0: cell | cell | ...
  TAB_VALUES_END: <tab title>
The legacy TITLE / TAB metadata lines and the first-tab ROW lines are kept
for backward compatibility.
"""
import json
import os
import sys
from urllib.parse import quote
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

SHEET_ID = os.environ.get("SHEET_ID", "1VST_969TvgGP8xTETIsmcvdIy7ZzEH56Ivvg2hCcv8s")
RANGE = os.environ.get("SHEET_RANGE", "A1:Z20")
TAB_RANGE_SUFFIX = os.environ.get("SHEET_TAB_RANGE", "A1:Z1000")
SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"


def _fetch_tab_values(sess, tab_title, range_suffix):
    """Fetch values for a single tab. Returns (status_code, rows_or_body)."""
    quoted_title = quote(tab_title, safe="")
    a1 = "'%s'!%s" % (tab_title.replace("'", "''"), range_suffix)
    url = "%s/%s/values/%s!%s" % (SHEETS_API, SHEET_ID, quoted_title, quote(range_suffix, safe=":"))
    # Use the properly-encoded range in the URL path.
    url = "%s/%s/values/%s" % (SHEETS_API, SHEET_ID, quote(a1, safe="'!:"))
    r = sess.get(url)
    if r.status_code == 200:
        return 200, r.json().get("values", [])
    return r.status_code, r.text[:500]


def main():
    raw = os.environ.get("GCP_CREDENTIALS")
    if not raw:
        print("NO_CREDS: GCP_CREDENTIALS not set", file=sys.stderr)
        sys.exit(2)
    info = json.loads(raw)
    creds = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
    sess = AuthorizedSession(creds)

    out = []
    out.append("SA_EMAIL: " + str(info.get("client_email")))
    out.append("SHEET_ID: " + SHEET_ID)

    tab_titles = []
    meta = sess.get(f"{SHEETS_API}/{SHEET_ID}")
    out.append("META_STATUS: " + str(meta.status_code))
    if meta.status_code != 200:
        out.append("META_BODY: " + meta.text[:500])
    else:
        m = meta.json()
        out.append("TITLE: " + str(m.get("properties", {}).get("title")))
        for sh in m.get("sheets", []):
            p = sh.get("properties", {})
            title = p.get("title")
            tab_titles.append(title)
            out.append("TAB: %s rows=%s cols=%s" % (
                title,
                p.get("gridProperties", {}).get("rowCount"),
                p.get("gridProperties", {}).get("columnCount"),
            ))

    # Legacy single-range read (first tab by default) for backward compatibility.
    r = sess.get(f"{SHEETS_API}/{SHEET_ID}/values/{RANGE}")
    out.append("VALUES_STATUS: " + str(r.status_code))
    if r.status_code == 200:
        rows = r.json().get("values", [])
        out.append("ROW_COUNT: " + str(len(rows)))
        for i, row in enumerate(rows):
            out.append("ROW %d: %s" % (i, " | ".join(str(c) for c in row)))
    else:
        out.append("VALUES_BODY: " + r.text[:500])

    # New: read every tab.
    for title in tab_titles:
        if title is None:
            continue
        status, payload = _fetch_tab_values(sess, title, TAB_RANGE_SUFFIX)
        out.append("TAB_VALUES_START: " + str(title))
        if status == 200:
            rows = payload
            out.append("TAB_ROW_COUNT: " + str(len(rows)))
            for i, row in enumerate(rows):
                out.append("TAB_ROW %d: %s" % (i, " | ".join(str(c) for c in row)))
        else:
            out.append("TAB_VALUES_ERROR: status=%s body=%s" % (status, payload))
        out.append("TAB_VALUES_END: " + str(title))

    text = "\n".join(out)
    with open("sheet_read_result.txt", "w") as fh:
        fh.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
