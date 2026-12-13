import json
import time
import re
from datetime import date
from pathlib import Path
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from google.genai.errors import APIError

from duunitori_scraper import JobLead, collect_job_links
from scraper import scrape_job_page
from analyzer import analyze_job, generate_cover_letter
from notifier import send_discord_notification

SEEN_FILE = Path("data/seen_jobs.json")
BACKUP_FILE = Path("data/scraped_leads.json")

# JOS ET OLE AAPELI, VOIT MUOKATA ARVOJA MIELUISAMMIKSI
MIN_SCORE_TO_NOTIFY = 6
MIN_SCORE_FOR_DRAFT = 8
DAILY_BATCH_LIMIT = 25

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SEEN_FILE = PROJECT_ROOT / "data" / "seen_jobs.json"
BACKUP_FILE = PROJECT_ROOT / "data" / "scraped_leads.json"


def save_cover_letter_draft(title: str, url: str, draft_text: str) -> Path:
    drafts_dir = PROJECT_ROOT / "data" / "drafts"
    drafts_dir.mkdir(parents=True, exist_ok=True)

    # Siistitään otsikosta turvallinen tiedostonimi
    safe_title = re.sub(r"[^a-zA-Z0-9äöåÄÖÅ]+", "_", title.lower()).strip("_")[:50]
    filename = f"{date.today().isoformat()}_{safe_title}.md"
    filepath = drafts_dir / filename

    content = (
        f"# Hakemusluonnos: {title}\n\n**Ilmoitus:** {url}\n\n---\n\n{draft_text}\n"
    )
    filepath.write_text(content, encoding="utf-8")
    return filepath


def load_seen_jobs() -> set[str]:
    if not SEEN_FILE.exists():
        return set()
    raw_data = json.loads(SEEN_FILE.read_text(encoding="utf-8"))
    return set(raw_data)


def save_seen_jobs(seen: set[str]) -> None:
    SEEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    SEEN_FILE.write_text(json.dumps(sorted(seen), indent=2), encoding="utf-8")


def run() -> None:
    load_dotenv()
    seen = load_seen_jobs()
    matches_to_send = []  # Kerätään osumat talteen, jotta voidaan järjestää ne

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            # 1. Katsotaan ensin, onko varmuuskopiossa vielä tutkimattomia
            leads: list[JobLead] = []
            if BACKUP_FILE.exists():
                raw_backup = json.loads(BACKUP_FILE.read_text(encoding="utf-8"))
                backup_leads = [JobLead(**item) for item in raw_backup]
                unseen_backup = [l for l in backup_leads if l.url not in seen]
                if unseen_backup:
                    print(f"Varmuuskopiossa jäljellä {len(unseen_backup)} ilmoitusta.")
                    leads = unseen_backup

            # 2. Jos varmuuskopio on tyhjä tai kaikki on käyty läpi, haetaan tuoreet Duunitorista
            if not leads:
                leads = collect_job_links(browser)

            new_leads = [lead for lead in leads if lead.url not in seen]
            batch = new_leads[:DAILY_BATCH_LIMIT]
            print(
                f"Tutkitaan tämän päivän erä: {len(batch)} / {len(new_leads)} jäljellä olevasta."
            )

            for lead in batch:
                print(f"Tutkitaan: {lead.title}...")
                job_text = scrape_job_page(browser, lead.url)
                if not job_text:
                    continue

                try:
                    evaluation = analyze_job(lead.title, job_text)
                    time.sleep(3)
                except APIError as e:
                    print(f" -> API-virhe ({e.code}), ohitetaan tältä erää.")
                    continue

                seen.add(lead.url)
                print(
                    f" -> Pisteet: {evaluation.match_score}/10 ({evaluation.role_type})"
                )

                if evaluation.match_score >= MIN_SCORE_TO_NOTIFY:
                    if evaluation.match_score >= MIN_SCORE_FOR_DRAFT:
                        print(" -> Huippuosuma! Luodaan räätälöity hakemusluonnos...")
                        try:
                            draft_text = generate_cover_letter(
                                lead.title, job_text, evaluation
                            )
                            draft_path = save_cover_letter_draft(
                                lead.title, lead.url, draft_text
                            )
                            print(f" -> Luonnos tallennettu: {draft_path.name}")
                            time.sleep(2)
                        except APIError as e:
                            print(
                                f" -> Luonnoksen luonti epäonnistui ({e.code}), jatketaan."
                            )

                    matches_to_send.append((lead, evaluation))

        finally:
            browser.close()
            save_seen_jobs(seen)

    # Järjestetään osumat parhaista pisteistä alaspäin (esim. 10/10 -> 9/10 -> 7/10)
    matches_to_send.sort(key=lambda item: item[1].match_score, reverse=True)

    if matches_to_send:
        print(
            f"\nLähetetään {len(matches_to_send)} osumaa Discordiin pistejärjestyksessä..."
        )
        for lead, evaluation in matches_to_send:
            send_discord_notification(lead.title, lead.url, evaluation)
            time.sleep(1)
    else:
        print("\nTässä erässä ei ollut yli rajan meneviä osumia.")

    print("Päivän ajo valmis!")


if __name__ == "__main__":
    run()
