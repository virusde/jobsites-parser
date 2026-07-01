from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
from bs4 import BeautifulSoup

URL = "https://www.linkedin.com/posts/mariya-kovrova_cdo-chiefdataofficer-datagovernance-share-7475416600020434944-Pr3L/"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
        locale="en-US",
    )
    page = ctx.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=30000)
    try:
        page.wait_for_selector(".modal__dismiss", timeout=4000)
        page.click(".modal__dismiss")
    except PWTimeout:
        pass
    page.wait_for_timeout(2000)
    html = page.content()
    browser.close()

soup = BeautifulSoup(html, "html.parser")

article = soup.find("article")
if article:
    print("=== ARTICLE PRETTIFY (first 5000 chars) ===")
    print(article.prettify()[:5000])
