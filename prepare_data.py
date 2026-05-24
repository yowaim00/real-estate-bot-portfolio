import pandas as pd
import os
from datetime import datetime
import gspread

# ── 1. AGENT LISTS ──
INHOUSE_AGENTS = [
    "Rajni Jha", "Shripriya Sharma", "Tanishk Katiyar", "Farzana Malik",
    "Khushi Singhal", "Shruti Kumari", "Bharat Yadav", "Ashra Anam",
    "Ritik Ritik", "Saurabh Kumar", "Vivek Dubey", "Mukesh Kumar",
]

SPREADSHEET_ID = "1xoH04WvY8ahwHaPQ-b3OaEgxv8VXpBDICWEc4n2k37g"
CREDENTIALS_FILE = "credentials.json"


def make_sheet_values(df):
    cleaned_df = df.copy()
    cleaned_df = cleaned_df.where(pd.notna(cleaned_df), "")
    cleaned_df = cleaned_df.astype(str)
    return [cleaned_df.columns.tolist()] + cleaned_df.values.tolist()


def upload_dataframe_to_sheet(spreadsheet, tab_name, df):
    try:
        worksheet = spreadsheet.worksheet(tab_name)
    except gspread.exceptions.WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(
            title=tab_name,
            rows=max(len(df) + 1, 1),
            cols=max(len(df.columns), 1),
        )

    values = make_sheet_values(df)
    worksheet.clear()
    worksheet.resize(rows=max(len(values), 1), cols=max(len(values[0]), 1))
    worksheet.update(values=values, range_name="A1")
    print(f"⬆️ Uploaded data to Google Sheet tab: {tab_name}")


def save_snapshot(clean_leads, visits_final, inv_final, deals_final, partners_final):
    snapshots_folder = "Snapshots"
    os.makedirs(snapshots_folder, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    backup_file = os.path.join(snapshots_folder, f"Golden_Dataset_Backup_{timestamp}.xlsx")

    with pd.ExcelWriter(backup_file, engine='xlsxwriter') as writer:
        clean_leads.to_excel(writer, sheet_name='Leads_Data', index=False)
        visits_final.to_excel(writer, sheet_name='Visits_Data', index=False)
        inv_final.to_excel(writer, sheet_name='Inventory_Data', index=False)
        deals_final.to_excel(writer, sheet_name='Deals_Data', index=False)
        partners_final.to_excel(writer, sheet_name='Partners_Data', index=False)

    print(f"💾 Local backup saved to: {backup_file}")
    return backup_file

def generate_clean_rows():
    print("🧹 Cleaning and enriching row-by-row data...")
    
    # Check if files exist
    visits_path = "raw_data/RAW_Visits.csv"
    leads_path = "raw_data/RAW_Leads.csv"
    inv_path = "raw_data/RAW_Inventory.csv"
    deals_path = "raw_data/RAW_Deals.csv"
    partners_path = "raw_data/RAW_Partners.csv"

    if not all(os.path.exists(p) for p in [visits_path, leads_path, inv_path, deals_path, partners_path]):
        print("❌ Error: Missing raw CSV files in the 'raw_data' folder! Make sure you ran the scraper.")
        return

    # Load Data
    visits = pd.read_csv(visits_path)
    leads = pd.read_csv(leads_path)
    inv = pd.read_csv(inv_path)
    deals = pd.read_csv(deals_path)
    partners = pd.read_csv(partners_path)

    # ==========================================
    # 2. ROW-BY-ROW: VISITS
    # ==========================================
    visits.columns = [str(c).strip() for c in visits.columns]

    CLOSED_STATUSES = {'Owner denied', 'Tenant denied', 'CP denied', 'CPRM denied', 'Backout', 'Shifting', 'Not Interested', 'Lost', 'Won'}
    SUCCESS_STATUSES = {'Done', 'Won', 'Shifting'}
    LOST_STATUSES = {'Owner denied', 'Tenant denied', 'CP denied', 'CPRM denied', 'Backout', 'Not Interested', 'Lost'}

    # Add Pipeline flag & Teams
    visits["Pipeline? (AUTO)"] = visits["Status"].apply(lambda s: "No" if str(s).strip() in CLOSED_STATUSES else "Yes")
    visits["Team (AUTO)"] = visits.get("on Behalf", pd.Series(dtype=str)).apply(lambda x: "Inhouse" if str(x).strip() in INHOUSE_AGENTS else "BDE")

    # U.T / R.V Calculation
    def calculate_ut_rv(df):
        results = [""] * len(df)
        dates = pd.to_datetime(df["Visit Date"], format="%d-%b-%Y", errors='coerce').dt.date.tolist()
        clients = df["Client Name"].astype(str).str.strip().tolist()
        sources = df["Source"].astype(str).str.strip().tolist()
        statuses = df["Status"].astype(str).str.strip().tolist()

        for i in range(len(df)):
            if statuses[i] not in SUCCESS_STATUSES or clients[i] in ["nan", "NA", ""]:
                continue
            
            is_same_day_duplicate = False
            for j in range(i):
                if clients[j] == clients[i] and sources[j] == sources[i] and statuses[j] in SUCCESS_STATUSES:
                    if dates[j] == dates[i]:
                        is_same_day_duplicate = True
                        break
            
            if is_same_day_duplicate:
                results[i] = ""
                continue
                
            earlier_visits = 0
            for j in range(len(df)):
                if clients[j] == clients[i] and sources[j] == sources[i] and statuses[j] in SUCCESS_STATUSES:
                    if dates[j] is not pd.NaT and dates[i] is not pd.NaT and dates[j] < dates[i]:
                        earlier_visits += 1
            
            results[i] = "U.T" if earlier_visits == 0 else "R.V"
            
        return results

    visits["_temp_datetime"] = pd.to_datetime(visits.get("Visit Date", "") + " " + visits.get("Visit time", ""), format="%d-%b-%Y %I:%M %p", errors="coerce")
    visits = visits.sort_values(by="_temp_datetime", ascending=True).reset_index(drop=True)
    visits["UT / RV (AUTO)"] = calculate_ut_rv(visits)
    visits = visits.sort_values(by="_temp_datetime", ascending=False).reset_index(drop=True)
    visits.drop(columns=["_temp_datetime"], inplace=True)

    # Rename to Exact Requested Visit Columns
    visits.rename(columns={
        "Visit time": "Visit Time",
        "CPRM": "CPRM (BDM)",
        "on Behalf": "On Behalf (Inhouse)",
        "Visit SubType ": "Visit SubType"
    }, inplace=True)

    # Blank Tracker Column
    visits["Tracker (AUTO)"] = ""

    # Enforce Exact Columns & Order
    visits_final_cols = [
        "Visit Date", "Visit Time", "Property Code", "Status", "Tenant Type", 
        "Channel Partner", "Client Name", "CPRM (BDM)", "Ground Sales", 
        "On Behalf (Inhouse)", "Source", "Society Name", "BHK", "Min Budget", 
        "Max Budget", "Furnishing Type", "UT / RV (AUTO)", "Visit SubType", 
        "Team (AUTO)", "Pipeline? (AUTO)", "Tracker (AUTO)"
    ]
    
    # Fill missing with blank to prevent crash
    for col in visits_final_cols:
        if col not in visits.columns:
            visits[col] = ""
            
    visits_final = visits[visits_final_cols]

    # ==========================================
    # 3. ROW-BY-ROW: LEADS
    # ==========================================
    leads.columns = [str(c).strip() for c in leads.columns]
    
    clean_leads = pd.DataFrame()
    clean_leads["Date"] = pd.to_datetime(leads["Created At"], errors='coerce').dt.date if "Created At" in leads.columns else "NA"
    clean_leads["Source"] = leads["Source"] if "Source" in leads.columns else "NA"
    clean_leads["Call Status"] = leads["Call Status"] if "Call Status" in leads.columns else "NA"
    clean_leads["Assigned To"] = leads["Owned By"] if "Owned By" in leads.columns else "NA"
    clean_leads["Lead No"] = leads["Lead No"] if "Lead No" in leads.columns else "NA"
    clean_leads["Client Name"] = leads["Name"] if "Name" in leads.columns else "NA"
    clean_leads["Updated At"] = leads["Updated At"] if "Updated At" in leads.columns else "NA"
    clean_leads["Created At"] = leads["Created At"] if "Created At" in leads.columns else "NA"
    clean_leads["Created By"] = leads["Created By"] if "Created By" in leads.columns else "NA"

    clean_leads = clean_leads.fillna("NA")
    
    # Enforce Exact Columns & Order
    leads_final_cols = ["Date", "Source", "Call Status", "Assigned To", "Lead No", "Client Name", "Updated At", "Created At", "Created By"]
    clean_leads = clean_leads[leads_final_cols]

    # ==========================================
    # 4. ROW-BY-ROW: INVENTORY
    # ==========================================
    inv.columns = [str(c).strip() for c in inv.columns]
    
    def make_boolean(v):
        s = str(v).strip().lower()
        if s in ("true", "1", "yes"): return "Yes"
        if s in ("false", "0", "no"): return "No"
        return "NA"

    if 'SANITIZED' in inv.columns: inv['SANITIZED'] = inv['SANITIZED'].apply(make_boolean)
    if 'Key' in inv.columns: inv['Key'] = inv['Key'].apply(make_boolean)

    # Rename to Exact Requested Inventory Columns
    inv.rename(columns={
        "PROPERTY CODE": "Property Code",
        "PROPERTY TITLE": "Title",
        "PROPERTY TYPE": "Property Type",
        "SANITIZED": "Sanitized",
        "Maintainance": "Maintenance", 
        "Created At Date": "Created Date",
        "Availability": "Availability"
    }, inplace=True)

    # Enforce Exact Columns & Order
    inv_final_cols = [
        "Property Code", "Title", "BHK", "Property Type", "Sanitized", 
        "Key", "Society", "Locality", "Channel Partner", "CPRM", 
        "Rent", "Maintenance", "Visit Count", "Created Date", "Created By", "Availability"
    ]
    
    # Fill missing with blank to prevent crash
    for col in inv_final_cols:
        if col not in inv.columns:
            inv[col] = ""
            
    inv_final = inv[inv_final_cols]

    # ==========================================
    # 5. ROW-BY-ROW: DEALS
    # ==========================================
    deals.columns = [str(c).strip() for c in deals.columns]
    
    clean_deals = pd.DataFrame()
    
    # Mapping the Deals columns to the exact Leads format
    clean_deals["Date"] = pd.to_datetime(deals["Created At"], errors='coerce').dt.date if "Created At" in deals.columns else "NA"
    clean_deals["Source"] = deals["Source"] if "Source" in deals.columns else "NA"
    clean_deals["Call Status"] = deals["Lead Status"] if "Lead Status" in deals.columns else "NA" 
    clean_deals["Assigned To"] = deals["Owned By"] if "Owned By" in deals.columns else "NA"
    clean_deals["Lead No"] = deals["Lead No"] if "Lead No" in deals.columns else "NA"
    clean_deals["Client Name"] = deals["Name"] if "Name" in deals.columns else "NA"
    clean_deals["Updated At"] = deals["Updated At"] if "Updated At" in deals.columns else "NA"
    clean_deals["Created At"] = deals["Created At"] if "Created At" in deals.columns else "NA"
    clean_deals["Created By"] = deals["Created By"] if "Created By" in deals.columns else "NA"

    clean_deals = clean_deals.fillna("NA")
    
    # Enforce Exact Columns & Order
    deals_final_cols = ["Date", "Source", "Call Status", "Assigned To", "Lead No", "Client Name", "Updated At", "Created At", "Created By"]
    deals_final = clean_deals[deals_final_cols]


    # ==========================================
    # 6. ROW-BY-ROW: PARTNERS
    # ==========================================
    partners.columns = [str(c).strip() for c in partners.columns]
    
    clean_partners = pd.DataFrame()
    
    # Mapping the Partners columns to the exact Leads format
    clean_partners["Date"] = pd.to_datetime(partners["Created At"], errors='coerce').dt.date if "Created At" in partners.columns else "NA"
    clean_partners["Source"] = partners["Source"] if "Source" in partners.columns else "NA"
    clean_partners["Call Status"] = partners["Lead Status"] if "Lead Status" in partners.columns else "NA" 
    clean_partners["Assigned To"] = partners["Owned By"] if "Owned By" in partners.columns else "NA"
    clean_partners["Lead No"] = partners["Lead No"] if "Lead No" in partners.columns else "NA"
    clean_partners["Client Name"] = partners["Name"] if "Name" in partners.columns else "NA"
    clean_partners["Updated At"] = partners["Updated At"] if "Updated At" in partners.columns else "NA"
    clean_partners["Created At"] = partners["Created At"] if "Created At" in partners.columns else "NA"
    clean_partners["Created By"] = partners["Created By"] if "Created By" in partners.columns else "NA"

    clean_partners = clean_partners.fillna("NA")
    
    # Enforce Exact Columns & Order
    partners_final_cols = ["Date", "Source", "Call Status", "Assigned To", "Lead No", "Client Name", "Updated At", "Created At", "Created By"]
    partners_final = clean_partners[partners_final_cols]


    # ==========================================
    # 7. SAVE TO MASTER DATABASE FILE
    # ==========================================
    output_file = "Golden_Dataset.xlsx"
    with pd.ExcelWriter(output_file, engine='xlsxwriter') as writer:
        clean_leads.to_excel(writer, sheet_name='Leads_Data', index=False)
        visits_final.to_excel(writer, sheet_name='Visits_Data', index=False)
        inv_final.to_excel(writer, sheet_name='Inventory_Data', index=False)
        deals_final.to_excel(writer, sheet_name='Deals_Data', index=False)
        partners_final.to_excel(writer, sheet_name='Partners_Data', index=False)
        
        for sheetname in writer.sheets:
            writer.sheets[sheetname].set_column(0, 25, 18)

    print(f"✅ DONE! Your row-by-row data is perfectly formatted and ready: {output_file}")

    save_snapshot(clean_leads, visits_final, inv_final, deals_final, partners_final)

    # ==========================================
    # 7. UPLOAD TO GOOGLE SHEETS & LOCAL BACKUP
    # ==========================================
    try:
        client = gspread.service_account(filename=CREDENTIALS_FILE)
        spreadsheet = client.open_by_key(SPREADSHEET_ID)

        tabs = {
            "Visits": visits_final,
            "Leads": clean_leads,
            "Inventory": inv_final,
            "Deals": deals_final,
            "Partners": partners_final
        }

        for tab_name, df in tabs.items():
            upload_dataframe_to_sheet(spreadsheet, tab_name, df)

    except Exception as e:
        print(f"❌ Error uploading to Google Sheets: {e}")

if __name__ == "__main__":
    generate_clean_rows()
    