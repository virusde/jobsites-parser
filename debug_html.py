from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
from bs4 import BeautifulSoup

URL = "https://www.linkedin.com/jobs/view/product-owner-at-change-4413805918/"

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
    for btn_sel in ["button.show-more-less-html__button--more", "button[aria-label*='more']"]:
        try:
            page.click(btn_sel, timeout=3000)
            break
        except PWTimeout:
            pass
    page.wait_for_timeout(1000)
    html = page.content()
    browser.close()

soup = BeautifulSoup(html, "html.parser")

# find description container
SELECTORS = [
    ".description__text",
    ".jobs-description-content__text",
    ".jobs-description__content",
    ".show-more-less-html__markup",
]
for sel in SELECTORS:
    el = soup.select_one(sel)
    if el:
        print(f"=== Found via: {sel} ===")
        print(el.prettify()[:6000])
        break
else:
    print("No description container found")
    # dump top-level body structure
    body = soup.find("body")
    if body:
        print(str(body)[:3000])
