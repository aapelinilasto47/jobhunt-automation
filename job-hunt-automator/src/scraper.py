from playwright.sync_api import (
    Browser,
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError,
)


def scrape_job_page(browser: Browser, url: str) -> str:
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    )
    page = context.new_page()

    try:
        page.goto(url, wait_until="domcontentloaded", timeout=20000)
        page.wait_for_timeout(1500)

        page.evaluate("""
            for (const tag of ['nav', 'footer', 'header', 'script', 'style']) {
                document.querySelectorAll(tag).forEach(el => el.remove());
            }
        """)

        # TODO 1: Etsi <main>-elementti, ja jos sitä ei löydy, ota <body>
        # Vinkki: page.query_selector("main") or page.query_selector("body")
        content_element = (
            page.query_selector(".description-box")
            or page.query_selector(".description--jobentry")
            or page.query_selector("main")
            or page.query_selector("body")
        )

        # TODO 2: Lue teksti (.inner_text()), jos content_element on olemassa, muuten ""
        raw_text = content_element.inner_text() if content_element else ""

        cleaned_lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
        return "\n".join(cleaned_lines)[:12000]

    except PlaywrightTimeoutError:
        print(f"Sivun lataus aikakatkesi: {url}")
        return ""
    finally:
        # TODO 3: Sulje context
        context.close()


if __name__ == "__main__":
    # Voit vaihtaa tähän jonkin äsken löytämistäsi Duunitori-osoitteista
    test_url = "https://duunitori.fi/tyopaikat/tyo/supplier-development-engineer-swsar-20697735"
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        text = scrape_job_page(browser, test_url)
        browser.close()

    print(f"Haettiin {len(text)} merkkiä tekstiä:\n")
    print(text[:600])
