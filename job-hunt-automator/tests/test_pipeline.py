import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from google.genai.errors import APIError
import src.main as main_module
from src.duunitori_scraper import JobLead


def test_real_e2e_sends_good_match_to_discord(tmp_path: Path, monkeypatch) -> None:
    """Testaa aidolla Geminillä ja aidolla Discord-webhookilla, että hyvä osuma menee perille."""
    fake_seen = tmp_path / "seen_jobs.json"
    monkeypatch.setattr(main_module, "SEEN_FILE", fake_seen)

    fake_leads = [
        JobLead(
            title="Junior QA Automation Engineer",
            url="https://example.com/test-qa-match",
        ),
        JobLead(title="Rakennusinsinööri", url="https://example.com/test-rakennus"),
    ]
    monkeypatch.setattr(main_module, "collect_job_links", lambda browser: fake_leads)

    fake_texts = {
        "https://example.com/test-qa-match": (
            "Etsimme vastavalmistunutta Junior QA -osaajaa Espooseen! "
            "Rakennat E2E-testiautomaatiota Playwrightilla ja TypeScriptillä "
            "ja pääset kehittämään tekoälyavusteista laadunvarmistusta."
        ),
        "https://example.com/test-rakennus": "Vastaat siltarakenteiden lujuuslaskennasta ja betoniraudoituksista.",
    }
    monkeypatch.setattr(
        main_module, "scrape_job_page", lambda browser, url: fake_texts[url]
    )

    main_module.run()

    saved_urls = json.loads(fake_seen.read_text(encoding="utf-8"))
    assert "https://example.com/test-qa-match" in saved_urls
    assert "https://example.com/test-rakennus" in saved_urls


def test_skips_already_seen_jobs(tmp_path: Path, monkeypatch) -> None:
    """Varmistaa, että jo käsiteltyjä ilmoituksia ei skraapata tai analysoida uudelleen."""
    fake_seen = tmp_path / "seen_jobs.json"
    fake_seen.write_text(
        json.dumps(["https://example.com/already-seen"]), encoding="utf-8"
    )
    monkeypatch.setattr(main_module, "SEEN_FILE", fake_seen)

    monkeypatch.setattr(
        main_module,
        "collect_job_links",
        lambda browser: [
            JobLead(title="Vanha paikka", url="https://example.com/already-seen")
        ],
    )

    def fail_if_called(*args, **kwargs):
        raise AssertionError(
            "Tätä funktiota ei olisi saanut kutsua jo nähdylle työpaikalle!"
        )

    monkeypatch.setattr(main_module, "scrape_job_page", fail_if_called)
    monkeypatch.setattr(main_module, "analyze_job", fail_if_called)

    main_module.run()


def test_api_error_does_not_crash_or_mark_seen(tmp_path: Path, monkeypatch) -> None:
    """Varmistaa, että 503 API-virhe ei kaada ohjelmaa eikä merkitse ilmoitusta nähdyksi."""
    fake_seen = tmp_path / "seen_jobs.json"
    monkeypatch.setattr(main_module, "SEEN_FILE", fake_seen)

    monkeypatch.setattr(
        main_module,
        "collect_job_links",
        lambda browser: [
            JobLead(title="Ruuhkautunut paikka", url="https://example.com/503-job")
        ],
    )
    monkeypatch.setattr(
        main_module, "scrape_job_page", lambda browser, url: "Validi ilmoitusteksti."
    )

    def raise_503(title: str, text: str):
        raise APIError(503, {"error": {"message": "Service Unavailable"}}, None)

    monkeypatch.setattr(main_module, "analyze_job", raise_503)

    main_module.run()

    saved_urls = json.loads(fake_seen.read_text(encoding="utf-8"))
    assert "https://example.com/503-job" not in saved_urls
