import os
import time
import requests
from dotenv import load_dotenv
from analyzer import JobEvaluation


def send_discord_notification(
    job_title: str, url: str, evaluation: JobEvaluation
) -> None:
    webhook_url = os.environ["DISCORD_WEBHOOK_URL"]

    color = 0x2ECC71 if evaluation.match_score >= 8 else 0x3498DB

    # Kootaan kaikki 2–3 myyntivalttia luetteloksi, jotta omat vahvuudet näkyvät kunnolla
    selling_points_text = (
        "\n".join(f"• {sp}" for sp in evaluation.selling_points)
        if evaluation.selling_points
        else "• Sopii profiiliisi ja osaamiseesi."
    )

    requirements_text = "\n".join(f"• {req}" for req in evaluation.hard_requirements)
    red_flags_text = (
        "\n".join(f" {rf}" for rf in evaluation.red_flags)
        if evaluation.red_flags
        else "✅ Ei esteitä"
    )

    # 1. Pääkortti: esittelee yrityksen, kaikki myyntivaltit sekä vaatimukset & huomiot rinnakkain
    main_embed = {
        "title": f"[{evaluation.match_score}/10] {job_title}",
        "url": url,
        "color": color,
        "description": (
            f"**{evaluation.role_type}** — {evaluation.company_summary}\n\n"
            f"🎯 **Myyntivalttisi:**\n{selling_points_text}\n\u200b"
        ),
        "fields": [
            {
                "name": "🛠️ Keskeiset vaatimukset",
                "value": requirements_text or "Ei eritelty",
                "inline": True,
            },
            {
                "name": "🚩 Huomioitavaa",
                "value": red_flags_text,
                "inline": True,
            },
        ],
    }

    response = requests.post(webhook_url, json={"embeds": [main_embed]}, timeout=10)
    response.raise_for_status()

    # 2. Huippuosumille (8–10/10) siisti kultainen laatikko hakemuskirjevinkeille
    if evaluation.application_tips:
        time.sleep(0.5)
        tips_formatted = "\n\n".join(f"• {tip}" for tip in evaluation.application_tips)
        tips_embed = {
            "title": f"📝 Vinkit hakemuskirjeeseen — {job_title}",
            "color": 0xF1C40F,
            "description": tips_formatted[:4000],
        }
        tip_response = requests.post(
            webhook_url, json={"embeds": [tips_embed]}, timeout=10
        )
        tip_response.raise_for_status()


if __name__ == "__main__":
    load_dotenv()
    dummy_eval = JobEvaluation(
        match_score=10,
        role_type="QA / Test Automation",
        company_summary="Pharmac edistää lääkitysturvallisuutta tarjoamalla lääkkeiden koneellista annosjakelua ja digitaalisia palveluita.",
        hard_requirements=[
            "Playwright / E2E",
            "AI-avusteinen testaus",
            "Suomi & englanti",
        ],
        selling_points=[
            "Opinnäytetyö (5/5) AI-avusteisesta laadunvarmistuksesta osuu suoraan roolin ytimeen.",
            "Käytännön kokemus Playwright- ja Vitest-automaatiosta sekä GitHub Actions -putkista Flyto Oy:n harjoittelusta.",
            "IT-tuki- ja asiakaspalvelutausta (Keuda, Tokmanni) auttaa uusien AI-testauskäytäntöjen jalkauttamisessa tiimille.",
        ],
        red_flags=["Määräaikainen tehtävä"],
        application_tips=[
            "Nosta heti hakemuksen alussa esiin arvosanalla 5 tehty opinnäytetyösi tekoälyavusteisesta laadunvarmistuksesta ja kytke se suoraan Pharmacin tarpeeseen pilotoida AI-testausmenetelmiä.",
            "Tuo vahvasti esille Flyto Oy:n QA Trainee -kokemuksesi (Playwright, CI/CD, GitHub Actions) osoituksena käytännön testausautomaatio-osaamisesta.",
            "Käytä esimerkkinä omaa Tournament Prediction Web App -projektiasi, joka todistaa kykysi rakentaa uudelleenkäytettäviä testikirjastoja osaksi kehitysprosessia.",
        ],
    )
    send_discord_notification(
        "Testiautomaation ja AI-avusteisen testauksen asiantuntija",
        "https://duunitori.fi",
        dummy_eval,
    )
    print("Testiviesti lähetetty Discordiin!")
