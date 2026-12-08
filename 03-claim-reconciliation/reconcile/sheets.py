"""Write the reconciled claims back to the team's Google Sheet.

The core pipeline needs no Google account. This module runs only when asked:
--dry-run prints what would be written; a real write needs a Google credential
(a service account shared on the sheet, or `gcloud auth application-default login`
with the spreadsheets scope) and `pip install -r requirements-sheets.txt`.
"""
import argparse
import csv
import json

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
COLUMNS = ["Claim No", "Ma don", "Loai claim", "So tien", "Ngay gui", "verdict", "approved_vnd", "reason"]


def to_values(rows):
    values = [COLUMNS]
    for r in sorted(rows, key=lambda r: r["Claim No"]):
        values.append([int(r[c]) if c == "approved_vnd" else r[c] for c in COLUMNS])
    return values


def write(spreadsheet_id, tab, values):
    import google.auth
    from googleapiclient.discovery import build

    creds, _ = google.auth.default(scopes=SCOPES)
    sheet = build("sheets", "v4", credentials=creds, cache_discovery=False).spreadsheets()
    res = sheet.values().update(
        spreadsheetId=spreadsheet_id, range=f"'{tab}'!A1",
        valueInputOption="RAW", body={"values": values},
    ).execute()
    # clear leftover rows from a longer earlier run only after the new rows are in
    sheet.values().clear(spreadsheetId=spreadsheet_id, range=f"'{tab}'!A{len(values) + 1}:Z").execute()
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", default="output/reconciled.csv")
    p.add_argument("--spreadsheet-id")
    p.add_argument("--tab", default="reconciled")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    with open(a.run, newline="", encoding="utf-8") as f:
        values = to_values(list(csv.DictReader(f)))
    if a.dry_run or not a.spreadsheet_id:
        print(f"would write {len(values) - 1} rows to tab '{a.tab}'")
        for row in values[:4]:
            print(json.dumps(row, ensure_ascii=False))
        return
    res = write(a.spreadsheet_id, a.tab, values)
    print(f"updated {res.get('updatedRows')} rows in {res.get('updatedRange')}")


if __name__ == "__main__":
    main()
