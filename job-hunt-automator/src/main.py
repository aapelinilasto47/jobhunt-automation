import json
import time
from pathlib import Path
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from google.genai.errors import APIError

from duunitori_scraper import JobLead, collect_job_links
from scraper import scrape_job_page
from analyzer import analyze_job, quick_score_jobs
from notifier import send_discord_notification

# JOS ET OLE AAPELI, VOIT MUOKATA ARVOJA MIELUISAMMIKSI
MIN_QUICK_SCORE = 6
MIN_SCORE_TO_NOTIFY = 6
DAILY_BATCH_LIMIT = 25

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SEEN_FILE = PROJECT_ROOT / "data" / "seen_jobs.json"
BACKUP_FILE = PROJECT_ROOT / "data" / "scraped_leads.json"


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
    scraped_batch: list[dict] = []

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

            # 3. Vaihe 1: Haetaan kaikkien ilmoitusten tekstit talteen
            for idx, lead in enumerate(batch):
                print(f"Haetaan teksti ({idx + 1}/{len(batch)}): {lead.title}...")
                job_text = scrape_job_page(browser, lead.url)
                if not job_text:
                    continue
                scraped_batch.append(
                    {
                        "id": str(idx),
                        "lead": lead,
                        "text": job_text,
                    }
                )
        finally:
            browser.close()

    if not scraped_batch:
        print("\nEi haettavia ilmoitustekstejä.")
        save_seen_jobs(seen)
        print("Päivän ajo valmis!")
        return

    # 4. Vaihe 2: Nopea batch-esiseulonta yhdellä API-kutsulla
    print(f"\nEsiseulotaan {len(scraped_batch)} ilmoitusta yhdellä batch-kutsulla...")
    try:
        quick_input = [
            {
                "id": item["id"],
                "title": item["lead"].title,
                "snippet": item["text"],
            }
            for item in scraped_batch
        ]
        quick_scores = quick_score_jobs(quick_input)
    except APIError as e:
        print(f" -> Batch-esiseulonnan API-virhe ({e.code}), ohitetaan tältä erää.")
        save_seen_jobs(seen)
        return

    candidates = []
    for item in scraped_batch:
        lead = item["lead"]
        score = quick_scores.get(item["id"], MIN_QUICK_SCORE)
        if score >= MIN_QUICK_SCORE:
            print(f" [HYVÄKSYTTY {score}/10] {lead.title}")
            candidates.append(item)
        else:
            print(f" [OHITETTU {score}/10] {lead.title}")
            seen.add(lead.url)

    # 5. Vaihe 3: Tarkempi analyysi vain esiseulonnan läpäisseille
    print(f"\nTehdään tarkempi analyysi {len(candidates)} ilmoitukselle...")
    try:
        for item in candidates:
            lead = item["lead"]
            job_text = item["text"]
            print(f"Analysoidaan tarkemmin: {lead.title}...")

            try:
                evaluation = analyze_job(lead.title, job_text)
                time.sleep(2)
            except APIError as e:
                print(f" -> API-virhe ({e.code}), ohitetaan tältä erää.")
                continue

            seen.add(lead.url)
            print(f" -> Pisteet: {evaluation.match_score}/10 ({evaluation.role_type})")

            if evaluation.match_score >= MIN_SCORE_TO_NOTIFY:
                matches_to_send.append((lead, evaluation))
    finally:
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
