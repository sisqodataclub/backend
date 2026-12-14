#!/usr/bin/env python3
"""Read the configured Google Sheet and write sheet_read_result.txt.

Modeled on seo/append_sheets.py (the working GSC pipeline):
  - google-auth AuthorizedSession against the Sheets v4 REST API
  - credentials resolved from $GCP_CREDENTIALS (JSON string)
"""
import json
import os
import sys
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

SHEET_ID = os.environ.get("SHEET_ID", "1VST_969TvgGP8xTETIsmcvdIy7ZzEH56Ivvg2hCcv8s")
RANGE = os.environ.get("SHEET_RANGE", "A1:Z20")
SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"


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

    meta = sess.get(f"{SHEETS_API}/{SHEET_ID}")
    out.append("META_STATUS: " + str(meta.status_code))
    if meta.status_code != 200:
        out.append("META_BODY: " + meta.text[:500])
    else:
        m = meta.json()
        out.append("TITLE: " + str(m.get("properties", {}).get("title")))
        for sh in m.get("sheets", []):
            p = sh.get("properties", {})
            out.append("TAB: %s rows=%s cols=%s" % (
                p.get("title"),
                p.get("gridProperties", {}).get("rowCount"),
                p.get("gridProperties", {}).get("columnCount"),
            ))

    r = sess.get(f"{SHEETS_API}/{SHEET_ID}/values/{RANGE}")
    out.append("VALUES_STATUS: " + str(r.status_code))
    if r.status_code == 200:
        rows = r.json().get("values", [])
        out.append("ROW_COUNT: " + str(len(rows)))
        for i, row in enumerate(rows):
            out.append("ROW %d: %s" % (i, " | ".join(str(c) for c in row)))
    else:
        out.append("VALUES_BODY: " + r.text[:500])

    text = "\n".join(out)
    with open("sheet_read_result.txt", "w") as fh:
        fh.write(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
