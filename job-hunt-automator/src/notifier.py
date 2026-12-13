import os
import requests
from dotenv import load_dotenv
from analyzer import JobEvaluation


def send_discord_notification(
    job_title: str, url: str, evaluation: JobEvaluation
) -> None:
    # TODO 1: Lue DISCORD_WEBHOOK_URL ympäristömuuttujista (os.environ["DISCORD_WEBHOOK_URL"])
    webhook_url = os.environ["DISCORD_WEBHOOK_URL"]

    # TODO 2: Valitse kortin väri (vihreä 0x2ECC71 jos match_score >= 8, muuten sininen 0x3498DB)
    color = 0x2ECC71 if evaluation.match_score >= 8 else 0x3498DB

    # Muotoillaan listat siisteiksi ranskalaisiksi viivoiksi Discordia varten
    requirements_text = (
        "\n".join(f"• {req}" for req in evaluation.hard_requirements) or "Ei eritelty"
    )
    selling_points_text = "\n".join(f"• {sp}" for sp in evaluation.selling_points)
    red_flags_text = (
        "\n".join(f"⚠️ {rf}" for rf in evaluation.red_flags)
        if evaluation.red_flags
        else "Ei merkittäviä esteitä"
    )

    embed = {
        "title": f"[{evaluation.match_score}/10] {job_title}",
        "url": url,
        "color": color,
        "description": f"**Rooli:** {evaluation.role_type}\n**Yritys:** {evaluation.company_summary}",
        "fields": [
            {
                "name": "🛠️ Keskeiset vaatimukset",
                "value": requirements_text[:1024],
                "inline": False,
            },
            {
                "name": "🎯 Sinun myyntivalttisi",
                "value": selling_points_text[:1024],
                "inline": False,
            },
            {
                "name": "🚩 Huomioitavaa",
                "value": red_flags_text[:1024],
                "inline": False,
            },
        ],
    }

    # TODO 3: Lähetä HTTP POST -pyyntö webhook_url-osoitteeseen (parametri json={"embeds": [embed]}, timeout=10)
    response = requests.post(webhook_url, json={"embeds": [embed]}, timeout=10)

    # TODO 4: Tarkista, että pyyntö onnistui (kutsu response.raise_for_status())
    response.raise_for_status()


if __name__ == "__main__":
    load_dotenv()
    dummy_eval = JobEvaluation(
        match_score=9,
        role_type="QA / Test Automation",
        company_summary="Testiyritys Oy on suomalainen ohjelmistotalo.",
        hard_requirements=["Playwright", "TypeScript", "Suomi & englanti"],
        selling_points=["Suora kokemus Playwrightista ja AI-koodin auditoinnista"],
        red_flags=[],
    )
    send_discord_notification(
        "Testi-ilmoitus: Junior QA Engineer", "https://duunitori.fi", dummy_eval
    )
    print("Testiviesti lähetetty Discordiin!")
