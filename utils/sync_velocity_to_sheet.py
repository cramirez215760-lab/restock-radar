import json
import gspread
from oauth2client.service_account import ServiceAccountCredentials

def sync_velocity_to_sheet(json_path="restock_velocity.json", sheet_name="Velocity Tracker"):
    # Authenticate with Google Sheets
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
    client = gspread.authorize(creds)

    # Open the sheet
    try:
        sheet = client.open(sheet_name).sheet1
    except gspread.exceptions.SpreadsheetNotFound:
        print(f"❌ Sheet '{sheet_name}' not found. Make sure it exists and is shared with your service account.")
        return

    # Clear existing data
    sheet.clear()

    # Load velocity data
    try:
        with open(json_path, "r") as f:
            velocity = json.load(f)
    except FileNotFoundError:
        print(f"❌ File '{json_path}' not found.")
        return

    # Prepare rows
    rows = [["Item ID", "Product Name", "Restock Count"]]
    for item_id, data in velocity.items():
        rows.append([item_id, data["product_name"], data["count"]])

    # Sync to sheet
    sheet.append_rows(rows)
    print(f"✅ Synced {len(rows)-1} SKUs to Google Sheet: {sheet_name}")

# Run when executed directly
if __name__ == "__main__":
    sync_velocity_to_sheet()