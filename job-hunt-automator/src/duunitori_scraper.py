import json
from dataclasses import dataclass
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from playwright.sync_api import Browser, sync_playwright
from dataclasses import asdict
from pathlib import Path


@dataclass
class JobLead:
    title: str
    url: str


# JOS ET OLE AAPELI, KÄYTÄ OMAA HAKUVAHTIA
BASE_SEARCH_URL = (
    "https://duunitori.fi/tyopaikat"
    "?haku=data+analysis+and+management+%28ala%29%3Bohjelmointi+ja+ohjelmistokehitys+%28ala%29"
    "%3Bpalvelukehitys+ja+-suunnittelu%2C+konsultointi+%28ala%29%3Bpeliala+%28ala%29"
    "&alue=kanta-h%C3%A4me%3Bpirkanmaa%3Buusimaa"
    "&order_by=date_posted"
)


def save_leads_backup(
    leads: list[JobLead], filepath: str = "data/scraped_leads.json"
) -> None:
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [asdict(lead) for lead in leads]
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Varmuuskopioitu {len(leads)} ilmoitusta tiedostoon {filepath}")


def collect_job_links(browser: Browser, max_pages: int = 3) -> list[JobLead]:
    seen_urls: set[str] = set()
    leads: list[JobLead] = []
    page = browser.new_page()

    try:
        for page_num in range(1, max_pages + 1):
            url = f"{BASE_SEARCH_URL}&sivu={page_num}"
            print(f"Haetaan hakuvahdin sivu {page_num}/{max_pages}...")
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(1500)

            soup = BeautifulSoup(page.content(), "html.parser")
            job_cards = soup.select("a.job-box__hover")

            if not job_cards:
                break

            for card in job_cards:
                href = card.get("href")
                if not href:
                    continue
                full_url = urljoin("https://duunitori.fi", href).split("?")[0]
                if full_url in seen_urls:
                    continue

                seen_urls.add(full_url)
                title = card.get_text(strip=True) or "Tuntematon tehtävä"
                leads.append(JobLead(title=title, url=full_url))
    finally:
        page.close()

    return leads


if __name__ == "__main__":

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        found_leads = collect_job_links(browser)
        browser.close()

    save_leads_backup(found_leads)

    print(f"Löydettiin {len(found_leads)} uniikkia ilmoitusta:")
    for lead in found_leads[380:]:
        print(f"- {lead.title}: {lead.url}")
