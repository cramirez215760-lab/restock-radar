import gspread
from oauth2client.service_account import ServiceAccountCredentials
import csv

def sync_csv_to_sheet(csv_path="restock_log.csv", sheet_name="Restock Radar"):
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
    client = gspread.authorize(creds)

    sheet = client.open("Restock Radar").sheet1
    sheet.clear()

    with open(csv_path, "r") as f:
        reader = csv.reader(f)
        rows = list(reader)
        sheet.append_rows(rows)

    print(f"✅ Synced {len(rows)} rows to Google Sheet: {sheet_name}")

if __name__ == "__main__":
    sync_csv_to_sheet()