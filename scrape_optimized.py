import pandas as pd

import os

import re

from datetime import datetime

from playwright.sync_api import sync_playwright



os.makedirs("raw_data", exist_ok=True)



def extract_data():

    now = datetime.now()

    first_day = now.replace(day=1)

   

    # --- THE FIXED TIME ENGINE ---

    start_date_title = first_day.strftime("%a %b %d")

    end_date_title = now.strftime("%a %b %d") # <--- Looks for "Wed Apr 01" instead of just "1"

   

    print(f"[DATE] Auto-Scraping from {start_date_title} to {end_date_title}...")



    with sync_playwright() as p:

        browser = p.chromium.launch(headless=False)

        context = browser.new_context(storage_state="auth.json")

        page = context.new_page()

        page.set_default_timeout(300000) # 5 minutes global timeout

        page.set_default_navigation_timeout(300000)



        try:

            # ==========================================

            # TASK 1: PROPERTY VISITS

            # ==========================================

            print("🚀 Task 1: Property Visits...")

            page.goto("https://adm.bivocalbirds.com/property-visit")
            try:
                page.wait_for_load_state("networkidle", timeout=10000)
            except:
                page.wait_for_timeout(1000)

            page.get_by_role("button", name="Advanced Filter").click()
            page.wait_for_timeout(500)

            page.locator("label").filter(has_text="Scheduled Date").get_by_label("Toggle calendar popup").click()
            page.wait_for_timeout(500)

            page.get_by_title(start_date_title).first.click()
            page.wait_for_timeout(1000)
           
            # --- THE FIX ---
            page.get_by_title(end_date_title).first.click()
            page.wait_for_timeout(2000)

            page.get_by_role("button", name="Search").click()
            page.wait_for_timeout(3000)

            page.get_by_role("combobox").select_option("500")
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except:
                page.wait_for_timeout(6000)



            # Use fast CSS locator
            try:
                page.locator("thead").locator("img").first.click(timeout=5000)
            except:
                page.locator("table th").first.click(timeout=5000)



            page.wait_for_load_state("networkidle") # Wait dynamically for DOM

            export_regex = re.compile(r"Export.*", re.I)
            page.get_by_role("button", name=export_regex).first.click(timeout=60000)



            with page.expect_download() as download_info:

                page.get_by_role("button", name=export_regex).last.click()

            download_info.value.save_as("raw_data/RAW_Visits.csv")

            print("✅ Visits Downloaded!")





            # ==========================================

            # TASK 2: INVENTORY

            # ==========================================

            print("\n🚀 Task 2: Inventory...")

            page.goto("https://adm.bivocalbirds.com/property")
            try:
                page.wait_for_load_state("networkidle", timeout=10000)
            except:
                page.wait_for_timeout(2000)

            page.get_by_role("button", name="Advanced Filter").click()
            page.wait_for_timeout(500)

            page.locator("label").filter(has_text="Created At").get_by_label("Toggle calendar popup").click()
            page.wait_for_timeout(500)

            page.get_by_title(start_date_title).first.click()
            page.wait_for_timeout(1000)

            # --- THE FIX ---
            page.get_by_title(end_date_title).first.click()
            page.wait_for_timeout(1000)

            page.get_by_role("button", name="Search").click()
            page.wait_for_timeout(1500)

            page.get_by_role("combobox").select_option("500")
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except:
                page.wait_for_timeout(3000)



            # Use fast CSS locator
            try:
                page.locator("thead").locator("img").first.click(timeout=5000)
            except:
                page.locator("table th").first.click(timeout=5000)



            page.wait_for_load_state("networkidle") # Wait dynamically for DOM

            page.get_by_role("button", name=export_regex).first.click(timeout=60000)

            with page.expect_download(timeout=60000) as download_info: 

                page.get_by_role("button", name=export_regex).last.click(timeout=60000)

            download_info.value.save_as("raw_data/RAW_Inventory.csv")

            print("✅ Inventory Downloaded!")





            # ==========================================

            # TASK 3: LEADS (Multi-Page Scrape)

            # ==========================================

            print("\n🚀 Task 3: Leads...")

            page.goto("https://adm.bivocalbirds.com/lead")

            page.wait_for_timeout(1000)



            page.get_by_role("button", name="Advanced Filter").click()

            page.wait_for_timeout(1500)



            page.locator("label").filter(has_text="Created At").get_by_label("Toggle calendar popup").click()

            page.wait_for_timeout(1500)



            page.get_by_title(start_date_title).first.click()

            page.wait_for_timeout(3000)

           

            # --- THE FIX ---

            page.get_by_title(end_date_title).first.click()

            page.wait_for_timeout(3000)



            page.get_by_role("button", name="Search").click()

            page.wait_for_timeout(3000)



            page.get_by_role("combobox").select_option("500")

            page.wait_for_timeout(45000) # Wait for 500 rows to load



            all_leads = []

            headers = []

            current_page = 1



            while True:

                print(f"📖 Reading Leads Page {current_page}...")

                rows = page.locator("table tbody tr").all()

                for row in rows:

                    cells = row.locator("td").all()

                    row_text = [c.inner_text().strip() for c in cells]

                    if row_text:

                        all_leads.append(row_text)



                if not headers:

                    header_cells = page.locator("table thead th").all()

                    headers = [h.inner_text().strip() for h in header_cells]



                next_page_num = str(current_page + 1)

                next_btn = page.get_by_role("button", name=next_page_num, exact=True)



                if next_btn.is_visible() and next_btn.is_enabled():

                    print(f"➡️ Clicking Page {next_page_num}...")

                    next_btn.click()

                    current_page += 1

                    page.wait_for_timeout(8000)

                else:

                    print(f"✅ Reached end of Leads. Total collected: {len(all_leads)}")

                    break



            if all_leads:

                df_leads = pd.DataFrame(all_leads, columns=headers if headers else None)

                cols_to_drop = [c for c in df_leads.columns if "Select" in str(c) or "Actions" in str(c) or c == ""]

                df_leads.drop(columns=cols_to_drop, inplace=True, errors='ignore')

                df_leads.to_csv("raw_data/RAW_Leads.csv", index=False)

                print("✅ Leads: All pages scraped successfully!")





            # ==========================================

            # TASK 4: DEALS (Multi-Page Scrape)

            # ==========================================

            print("\n🚀 Task 4: Deals...")

            page.goto("https://adm.bivocalbirds.com/dashboard")

            page.wait_for_timeout(2000)

           

            page.get_by_role("link", name="Deals").click()

            page.wait_for_timeout(3000)

           

            page.get_by_role("button", name="Advanced Filter").click()

            page.wait_for_timeout(1500)

           

            page.locator("label").filter(has_text="Created At").get_by_label("Toggle calendar popup").click()

            page.wait_for_timeout(1500)

           

            page.get_by_title(start_date_title).first.click()

            page.wait_for_timeout(1500)

           

            # --- THE FIX ---

            page.get_by_title(end_date_title).first.click()

            page.wait_for_timeout(1500)

           

            page.get_by_role("button", name="Search").click()

            page.wait_for_timeout(3000)

           

            page.get_by_role("combobox").select_option("500")

            page.wait_for_timeout(45000) # Wait for 500 rows to load

           

            all_deals = []

            deal_headers = []

            current_deal_page = 1



            while True:

                print(f"📖 Reading Deals Page {current_deal_page}...")

                rows = page.locator("table tbody tr").all()

                for row in rows:

                    cells = row.locator("td").all()

                    row_text = [c.inner_text().strip() for c in cells]

                    if row_text:

                        all_deals.append(row_text)



                if not deal_headers:

                    header_cells = page.locator("table thead th").all()

                    deal_headers = [h.inner_text().strip() for h in header_cells]



                next_page_num = str(current_deal_page + 1)

                next_btn = page.get_by_role("button", name=next_page_num, exact=True)



                if next_btn.is_visible() and next_btn.is_enabled():

                    print(f"➡️ Clicking Page {next_page_num}...")

                    next_btn.click()

                    current_deal_page += 1

                    page.wait_for_timeout(9000)

                else:

                    print(f"✅ Reached end of Deals. Total collected: {len(all_deals)}")

                    break



            if all_deals:

                df_deals = pd.DataFrame(all_deals, columns=deal_headers if deal_headers else None)

                cols_to_drop = [c for c in df_deals.columns if "Select" in str(c) or "Actions" in str(c) or c == ""]

                df_deals.drop(columns=cols_to_drop, inplace=True, errors='ignore')

                df_deals.to_csv("raw_data/RAW_Deals.csv", index=False)

                print("✅ Deals: All pages scraped successfully!")

            # ==========================================
            # TASK 5: PARTNERS (Multi-Page Scrape)
            # ==========================================
            print("\n🚀 Task 5: Partners...")
            page.goto("https://adm.bivocalbirds.com/dashboard")
            page.wait_for_timeout(2000)
            
            page.get_by_role("link", name="Partners").click()
            page.wait_for_timeout(3000)
            
            page.get_by_role("button", name="Advanced Filter").click()
            page.wait_for_timeout(1500)
            
            page.locator("label").filter(has_text="Created At").get_by_label("Toggle calendar popup").click()
            page.wait_for_timeout(1500)
            
            page.get_by_title(start_date_title).first.click()
            page.wait_for_timeout(1500)
            
            page.get_by_title(end_date_title).first.click()
            page.wait_for_timeout(1500)
            
            page.get_by_role("button", name="Search").click()
            page.wait_for_timeout(3000)
            
            page.get_by_role("combobox").select_option("500")
            page.wait_for_timeout(45000)
            
            all_partners = []
            partner_headers = []
            current_partner_page = 1

            while True:
                print(f"📖 Reading Partners Page {current_partner_page}...")
                rows = page.locator("table tbody tr").all()
                for row in rows:
                    cells = row.locator("td").all()
                    row_text = [c.inner_text().strip() for c in cells]
                    if row_text:
                        all_partners.append(row_text)

                if not partner_headers:
                    header_cells = page.locator("table thead th").all()
                    partner_headers = [h.inner_text().strip() for h in header_cells]

                next_page_num = str(current_partner_page + 1)
                next_btn = page.get_by_role("button", name=next_page_num, exact=True)

                if next_btn.is_visible() and next_btn.is_enabled():
                    print(f"➡️ Clicking Page {next_page_num}...")
                    next_btn.click()
                    current_partner_page += 1
                    page.wait_for_timeout(9000)
                else:
                    print(f"✅ Reached end of Partners. Total collected: {len(all_partners)}")
                    break

            if all_partners:
                df_partners = pd.DataFrame(all_partners, columns=partner_headers if partner_headers else None)
                cols_to_drop = [c for c in df_partners.columns if "Select" in str(c) or "Actions" in str(c) or c == ""]
                df_partners.drop(columns=cols_to_drop, inplace=True, errors='ignore')
                df_partners.to_csv("raw_data/RAW_Partners.csv", index=False)
                print("✅ Partners: All pages scraped successfully!")

        except Exception as e:

            print(f"❌ Error: {e}")

            page.screenshot(path="raw_data/final_error_report.png")



        finally:

            browser.close()



if __name__ == "__main__":

    extract_data()

    print("\n🎯 ALL DATABASE EXTRACTION TASKS COMPLETE.")