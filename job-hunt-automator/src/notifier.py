import os
import requests
from dotenv import load_dotenv
from analyzer import JobEvaluation


def send_discord_notification(
    job_title: str, url: str, evaluation: JobEvaluation
) -> None:
    webhook_url = os.environ["DISCORD_WEBHOOK_URL"]

    color = 0x2ECC71 if evaluation.match_score >= 8 else 0x3498DB

    # Näytetään päällimmäisenä vain yksi ydinpointti
    top_match = (
        evaluation.selling_points[0]
        if evaluation.selling_points
        else "Sopii profiiliisi."
    )

    # Kootaan tarkemmat tiedot klikattavan spoiler-laatikon sisälle
    requirements_text = "\n".join(f"• {req}" for req in evaluation.hard_requirements)
    selling_points_text = "\n".join(f"• {sp}" for sp in evaluation.selling_points)
    red_flags_text = (
        "\n".join(f"⚠️ {rf}" for rf in evaluation.red_flags)
        if evaluation.red_flags
        else "Ei merkittäviä esteitä"
    )

    hidden_details = (
        f"||**🛠️ Vaatimukset:**\n{requirements_text}\n\n"
        f"**🎯 Kaikki myyntivaltit:**\n{selling_points_text}\n\n"
        f"**🚩 Huomioitavaa:**\n{red_flags_text}||"
    )

    embed = {
        "title": f"[{evaluation.match_score}/10] {job_title}",
        "url": url,
        "color": color,
        "description": (
            f"**{evaluation.role_type}** — {evaluation.company_summary}\n\n"
            f"💡 **Miksi sopii:** {top_match}\n\n"
            f"🔍 *Klikkaa alta lisätiedot auki:*\n{hidden_details[:3500]}"
        ),
    }

    response = requests.post(webhook_url, json={"embeds": [embed]}, timeout=10)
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
