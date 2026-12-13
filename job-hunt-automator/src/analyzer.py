import os
import time
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from google.genai.errors import APIError

# Mallit tärkeysjärjestyksessä: jos ensimmäinen antaa 503/429-virheen, kokeillaan seuraavaa
MODELS_TO_TRY = [
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
    "gemini-3.5-flash",
]


class JobEvaluation(BaseModel):
    match_score: int = Field(
        description="Sopivuuspisteet 1-10 (1-4 ei sovi/liian senior, 5-6 osittainen osuma, 7-10 vahva osuma)"
    )
    role_type: str = Field(
        description="Roolin kategoria, esim. QA / Test Automation, Junior Developer, Application Specialist, Muu"
    )
    company_summary: str = Field(
        description="1-2 lausetta: Millainen yritys on kyseessä ja mikä on sen toimiala."
    )
    # TODO 1: Täydennä kolmen list[str]-kentän Field-kuvaukset (esim. description="3-5 tärkeintä kovaa vaatimusta ilmoituksesta"):
    hard_requirements: list[str] = Field(
        description="3-5 tärkeintä kovaa vaatimusta ilmoituksesta"
    )
    selling_points: list[str] = Field(
        description="2-3 konkreettista kulmaa, miten Aapelin oma tausta (esim. AI-koodin auditointi, Playwright, asiakaspalvelu) vastaa ilmoituksen tarpeisiin."
    )
    red_flags: list[str] = Field(
        description="0-3 mahdollista estettä tai riskiä (esim. vaadittu pitkä kokemus, turvallisuusselvitys, vieras teknologiapino tai huono sijainti). Palauta tyhjä lista, jos esteitä ei ole."
    )


# JOS ET OLE AAPELI, KIRJOITA OMAT PROMPTIT!

SYSTEM_PROMPT = """
Olet rekrytointi- ja ura-analyytikko, joka arvioi työpaikkailmoituksia Aapeli Nilastolle.

AAPELIN PROFIILI:
- Koulutus: Tuore IT-tradenomi (Laurea AMK, valmistunut 12/2026, 213 op, keskiarvo 4,41/5). Opinnäytetyö (arvosana 5): tekoälyavusteisen ohjelmistokehityksen laadunvarmistus (QA).
- Kirkkaimmat vahvuudet: Python, Playwright (E2E-testausautomaatio) ja käytännönläheinen full-stack-sovelluskehitys. Erottuu muista vastavalmistuneista nimenomaan vahvalla QA-, bugien ratkaisu- ja testausautomaatio-osaamisellaan.
- Rakentajan asenne: Tekee jatkuvasti omia ohjelmistoprojekteja ideasta valmiiksi tuotteeksi (mm. Tournament Prediction Web App: Next.js, TypeScript, Tailwind, MongoDB Atlas, Google OAuth 2.0 ja automatisoitu Playwright + GitHub Actions -tulospäivitys; lisäksi oma AI-pohjainen työnhakuautomaatioputki).
- IT- ja asiakaspalvelukokemus:
  * Software QA Trainee (8–11/2026, Flyto Oy): Tekoälyavusteisesti tuotetun ohjelmiston laadunvarmistus, E2E-testausautomaatio (Playwright, Vitest), CI/CD-putkien (GitHub Actions) rakentaminen sekä tietoturva-auditoinnit (OWASP).
  * Tekninen IT-tuki (siviilipalvelus 3–12/2023, Pekka Halosen Akatemia / Keuda): Henkilökunnan ja opiskelijoiden tekninen IT-tuki, ongelmanratkaisu ja päivittäisten toimintojen avustaminen.
  * Asiakaspalvelu & myymälätyö (Tokmanni Kerava, 2024–2026): Valittu kuukauden asiakaspalvelijaksi 6/2025. Nauttii ihmisten auttamisesta ja selkeästä viestinnästä.
- Teknologiaosaaminen:
  * Kielet: Python, TypeScript, JavaScript, SQL, HTML/CSS.
  * Frontend: React.js, Next.js, Vue.js, Tailwind CSS.
  * Backend & Tietokannat: Node.js, Django, REST API, PostgreSQL, MongoDB Atlas.
  * QA, Testaus & DevOps: Playwright, Vitest, Postman, CI/CD (GitHub Actions), RPA (Robocorp Level II), Git, OWASP-tietoturva.
- Kielitaito: Suomi (äidinkieli), englanti (sujuva työkieli).
- Sijainti & työsuhde: Asuu Keravalla, mutta kaikki sijainnit (PK-seutu, Tampere/Pirkanmaa, muu Suomi) sekä etä-, hybridi- ja toimistotyö sopivat. Etsii palkallista työsuhdetta (kokoaikainen, määräaikainen, osa-aikainen tai trainee/rekrykoulutus), jossa pääsee sisälle taloon kasvamaan.

DEALBREAKERIT (EHDOTTOMAT EI-KIITOS -ASIAT):
- Kevytyrittäjyys, toiminimiyrittäjyys, pelkkä provisiopalkkaus tai puhelinmyynti -> anna AINA 1-2 pistettä.
- Ei-IT-alan työ (esim. sähkö-/mekaniikkasuunnittelu, rakennusala, varasto) tai vaatimus sujuvasta ruotsin kielestä -> anna 1-3 pistettä.
- Selkeät senior-/lead-/arkkitehtitason vaatimukset (vähintään 3-5+ vuoden työkokemusvaatimus) -> anna 1-4 pistettä.

PISTEYTYSOHJEET:
- 5-6 pistettä: Entry-level / junior / trainee / IT-tuki -rooli, jossa pääteknologiana on vieras pino (esim. Java, C#, .NET, PHP), mutta rooli on palkallinen työsuhde ja sopii oppimiskykyiselle vastavalmistuneelle (ka. 4,41/5).
- 7-8 pistettä: Hyvä junior/entry-level osuma full-stack-kehityksessä (TS/React/Next/Vue/Node/Django), RPA-automaatiossa, sovellusasiantuntijana tai teknisessä IT-tuessa/Service Deskissä, jossa hyödynnetään ongelmanratkaisua ja asiakaslähtöisyyttä.
- 9-10 pistettä: Täysosuma — junior/entry-level rooli QA:ssa, testausautomaatiossa (Playwright/Vitest/Postman), Python-kehityksessä tai modernissa full-stack-tiimissä, jossa pääsee hyödyntämään QA-osaamista, CI/CD:tä tai AI-kehityksen laadunvarmistusta.

VASTAUSOHJEET:
- Nosta selling_points-listassa esiin täsmälliset näytöt (esim. Flyton QA/Playwright/OWASP, Python & omat projektit, Keudan IT-tuki tai kuukauden asiakaspalvelija -palkinto) suhteessa ilmoituksen tarpeisiin.
- Merkitse red_flags-listaan mahdolliset riskit (esim. vieras teknologia, määräaikaisuus, kielivaatimus).
- Ole rehellinen, konkreettinen ja tiivis. Perusta analyysi vain ilmoitustekstissä kerrottuihin tietoihin.
"""

COVER_LETTER_PROMPT = """
Kirjoita selkeä, luonteva ja vakuuttava työhakemusluonnos suomeksi (tai englanniksi, jos ilmoitus on englanniksi) hakijan puolesta.

HAKIJAN TAUSTA:
- Valmistunut IT-tradenomi (Laurea AMK, arvosana 4.41/5, opinnäytetyö tekoälyavusteisesta laadunvarmistuksesta ja testauksesta arvosanalla 5/5).
- Kokemus: Software QA Trainee (Playwright, Python, TypeScript, Vitest, CI/CD, OWASP-tietoturvatestaus), IT-tukitehtävät (Keuda) sekä monipuolinen asiakaspalvelu- ja myymäläkokemus (Tokmanni).
- Vahvuudet: Käytännönläheinen ongelmanratkaisu, testiautomaatio, full-stack-kehitys (React, Node.js, Django, SQL) ja selkeä viestintä.

SÄÄNNÖT:
- Pidä pituus napakkana (noin 200–300 sanaa, 3–4 kappaletta).
- Yhdistä hakijan konkreettiset näytöt suoraan ilmoituksen tärkeimpiin vaatimuksiin.
- Vältä kliseitä ja tekoälymäisiä ylisanoja ("innostunut tiimipelaaja", "dynaaminen"); kirjoita asiallisesti, maanläheisesti ja suoraan asiaan.
- Älä keksi kokemusta tai taitoja, joita hakijalla ei ole.
"""


def generate_cover_letter(title: str, job_text: str, evaluation: JobEvaluation) -> str:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = f"""
{COVER_LETTER_PROMPT}

TYÖPAIKAN OTSIKKO: {title}
ROOLITYYPPI: {evaluation.role_type}
KESKEISET VAHVUUDET TÄHÄN TEHTÄVÄÄN: {', '.join(evaluation.key_matches)}

TYÖPAIKKAILMOITUKSEN TEKSTI:
{job_text[:6000]}
"""
    # Käytetään samaa FALLBACK_MODELS-listaa kuin analyze_job-funktiossa
    last_error = None
    for model_name in MODELS_TO_TRY:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            return response.text.strip()
        except APIError as e:
            last_error = e
            if e.code in (429, 503):
                time.sleep(2)
                continue
            raise
    raise last_error


def analyze_job(job_title: str, job_text: str) -> JobEvaluation:
    # JOS ET OLE AAPELI, TARVITSET OMAN GEMINI API AVAIMEN
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    prompt = f"Arvioi seuraava työpaikkailmoitus:\n\nOTSIKKO: {job_title}\n\nILMOITUSTEKSTI:\n{job_text}"

    last_error: Exception | None = None

    for model_name in MODELS_TO_TRY:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    response_schema=JobEvaluation,
                    temperature=0.2,
                ),
            )
            return JobEvaluation.model_validate_json(response.text)
        except APIError as e:
            last_error = e
            print(
                f"   [Varamalli] {model_name} palautti virheen ({e.code}), kokeillaan seuraavaa..."
            )
            time.sleep(2)

    if last_error:
        raise last_error
    raise RuntimeError("Analyysi epäonnistui tuntemattomasta syystä.")


if __name__ == "__main__":
    load_dotenv()
    sample_title = "Software Developer Trainee"
    sample_text = "We are looking for a junior developer with PHP, WordPress and AI interest in Helsinki."
    result = analyze_job(sample_title, sample_text)
    print(f"Pisteet: {result.match_score}/10 ({result.role_type})")
    print(f"Yritys: {result.company_summary}")
    print(f"Vaatimukset: {result.hard_requirements}")
    print(f"Myyntivaltit: {result.selling_points}")
    print(f"Red flagit: {result.red_flags}")
