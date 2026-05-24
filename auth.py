from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    context = browser.new_context()
    page = context.new_page()
    page.goto("https://adm.bivocalbirds.com/login") 
    
    input("Log in, enter OTP, reach the dashboard. Press ENTER here in the terminal when done...")
    
    context.storage_state(path="auth.json")
    print("Session saved to auth.json!")
    browser.close()