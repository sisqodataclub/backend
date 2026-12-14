#!/usr/bin/env python3
"""Write to the configured Google Sheet and write sheet_write_result.txt.

Modes (WRITE_MODE env):
  CHECK  - READ-ONLY permission check: GET spreadsheet metadata and GET values
           only. No APPEND, CLEAR, or UPDATE is ever issued in CHECK mode.
           Reports WRITE_PERMISSION: YES/NO based on metadata access.
  APPEND - append rows to the end of the given tab (values.append).
  UPDATE - overwrite a specific range (values.update, RAW).
"""
import json
import os
import sys
from urllib.parse import quote
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

SHEET_ID = os.environ.get("SHEET_ID", "1VST_969TvgGP8xTETIsmcvdIy7ZzEH56Ivvg2hCcv8s")
TAB = os.environ.get("WRITE_TAB") or os.environ.get("SHEET_TAB") or "Sheet9"
RANGE = os.environ.get("WRITE_RANGE") or os.environ.get("SHEET_RANGE") or "A1"
MODE = os.environ.get("WRITE_MODE", "CHECK").upper()
VALUES_RAW = os.environ.get("WRITE_VALUES", "")
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"


def _a1(tab, rng):
    return "'%s'!%s" % (tab.replace("'", "''"), rng)


def _append(sess, tab, rows):
    a1 = _a1(tab, "A1")
    url = "%s/%s/values/%s:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS" % (
        SHEETS_API, SHEET_ID, quote(a1, safe="'!:"))
    return sess.post(url, json={"values": rows})


def _update(sess, tab, rng, rows):
    a1 = _a1(tab, rng)
    url = "%s/%s/values/%s?valueInputOption=RAW" % (
        SHEETS_API, SHEET_ID, quote(a1, safe="'!:"))
    return sess.put(url, json={"values": rows})


def _get_values(sess, tab, rng):
    a1 = _a1(tab, rng)
    url = "%s/%s/values/%s" % (
        SHEETS_API, SHEET_ID, quote(a1, safe="'!:"))
    return sess.get(url)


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
    out.append("MODE: " + MODE)
    out.append("TAB: " + TAB)
    out.append("RANGE: " + RANGE)

    meta = sess.get(f"{SHEETS_API}/{SHEET_ID}")
    out.append("META_STATUS: " + str(meta.status_code))
    if meta.status_code == 200:
        m = meta.json()
        out.append("TITLE: " + str(m.get("properties", {}).get("title")))
        tabs = [sh.get("properties", {}).get("title") for sh in m.get("sheets", [])]
        out.append("TABS: " + ", ".join(str(t) for t in tabs))
    else:
        out.append("META_BODY: " + meta.text[:500])

    if MODE == "CHECK":
        # READ-ONLY: only GET metadata + GET values. No writes.
        gv = _get_values(sess, TAB, RANGE)
        out.append("GET_VALUES_STATUS: " + str(gv.status_code))
        if gv.status_code == 200:
            out.append("GET_VALUES_BODY: " + gv.text[:500])
        else:
            out.append("GET_VALUES_BODY: " + gv.text[:500])
        out.append("WRITE_PERMISSION: YES" if meta.status_code == 200 else "WRITE_PERMISSION: NO")
        out.append("NO_WRITES_PERFORMED")
    elif MODE == "APPEND":
        rows = json.loads(VALUES_RAW) if VALUES_RAW else []
        r = _append(sess, TAB, rows)
        out.append("APPEND_STATUS: " + str(r.status_code))
        out.append("APPEND_BODY: " + r.text[:800])
        if r.status_code == 200:
            out.append("APPENDED_RANGE: " + str(r.json().get("updates", {}).get("updatedRange")))
    elif MODE == "UPDATE":
        rows = json.loads(VALUES_RAW) if VALUES_RAW else []
        r = _update(sess, TAB, RANGE, rows)
        out.append("UPDATE_STATUS: " + str(r.status_code))
        out.append("UPDATE_BODY: " + r.text[:800])
        if r.status_code == 200:
            out.append("UPDATED_RANGE: " + str(r.json().get("updatedRange")))
    else:
        out.append("ERROR: unknown WRITE_MODE " + MODE)

    with open("sheet_write_result.txt", "w") as f:
        f.write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
