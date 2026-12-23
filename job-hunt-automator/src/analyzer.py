import os
import time
from typing import Type, TypeVar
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

# Jos malli palauttaa 503 tai 429, laitetaan se jäähylle (sekunteina)
COOLDOWN_SECONDS = 300
_MODEL_COOLDOWN_UNTIL: dict[str, float] = {}

T = TypeVar("T", bound=BaseModel)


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
    hard_requirements: list[str] = Field(
        description="3-5 tärkeintä kovaa vaatimusta ilmoituksesta"
    )
    selling_points: list[str] = Field(
        description="2-3 konkreettista kulmaa, miten hakijan oma tausta (esim. AI-koodin auditointi, Playwright, asiakaspalvelu) vastaa ilmoituksen tarpeisiin."
    )
    red_flags: list[str] = Field(
        description="0-3 mahdollista estettä tai riskiä (esim. vaadittu pitkä kokemus, turvallisuusselvitys, vieras teknologiapino tai huono sijainti). Palauta tyhjä lista, jos esteitä ei ole."
    )
    application_tips: list[str] = Field(
        default_factory=list,
        description=(
            "Jos match_score on 8–10, anna 3 perusteellista ja konkreettista vinkkiä (2–3 virkettä per vinkki) "
            "hakemuskirjeen kirjoittamiseen: mitä teknologioita, projekteja, opinnäytetyötä tai "
            "työkokemusta hakijan kannattaa nostaa esiin ja miten ne kytketään tämän yrityksen tarpeisiin. "
            "Jos match_score < 8, palauta tyhjä lista."
        ),
    )


class QuickJobScore(BaseModel):
    id: str = Field(
        description="Ilmoituksen täsmällinen ID, joka annettiin syötteessä."
    )
    quick_score: int = Field(
        description="Nopea sopivuusarvio 1-10 (1-4 ei sovi/senior/ei-IT, 5-6 rajatapaus tai trainee, 7-10 vahva osuma)"
    )


class BatchQuickEvaluation(BaseModel):
    scores: list[QuickJobScore]


SYSTEM_PROMPT = """
Olet rekrytointi- ja ura-analyytikko, joka arvioi työpaikkailmoituksia Aapeli Nilastolle.

AAPELIN PROFIILI:
- Koulutus: Tuore IT-tradenomi (Laurea AMK, valmistunut 12/2026, 213 op, keskiarvo 4,41/5). Opinnäytetyö (arvosana 5): tekoälyavusteisen ohjelmistokehityksen laadunvarmistus (QA).
- Kirkkaimmat vahvuudet: Python, Playwright (E2E-testausautomaatio) ja käytännönläheinen full-stack-sovelluskehitys. Erottuu muista vastavalmistuneista nimenomaan vahvalla QA-, bugien ratkaisu- ja testausautomaatio-osaamisellaan.
- Rakentajan asenne: Tekee jatkuvasti omia ohjelmistoprojekteja ideasta valmiiksi tuotteeksi (mm. Tournament Prediction Web App: Next.js, TypeScript, Tailwind, MongoDB Atlas, Google OAuth 2.0 ja automatisoitu Playwright + GitHub Actions -tulospäivitys; lisäksi oma AI-pohjainen työnhakuautomaatioputki).
- IT- ja asiakaspalvelukokemus:
  - Software QA Trainee (8–11/2026, Flyto Oy): Tekoälyavusteisesti tuotetun ohjelmiston laadunvarmistus, E2E-testausautomaatio (Playwright, Vitest), CI/CD-putkien (GitHub Actions) rakentaminen sekä tietoturva-auditoinnit (OWASP).
  - Tekninen IT-tuki (siviilipalvelus 3–12/2023, Pekka Halosen Akatemia / Keuda): Henkilökunnan ja opiskelijoiden tekninen IT-tuki, ongelmanratkaisu ja päivittäisten toimintojen avustaminen.
  - Asiakaspalvelu & myymälätyö (Tokmanni Kerava, 2024–2026): Valittu kuukauden asiakaspalvelijaksi 6/2025. Nauttii ihmisten auttamisesta ja selkeästä viestinnästä.
- Teknologiaosaaminen:
  - Kielet: Python, TypeScript, JavaScript, SQL, HTML/CSS.
  - Frontend: React.js, Next.js, Vue.js, Tailwind CSS.
  - Backend & Tietokannat: Node.js, Django, REST API, PostgreSQL, MongoDB Atlas.
  - QA, Testaus & DevOps: Playwright, Vitest, Postman, CI/CD (GitHub Actions), RPA (Robocorp Level II), Git, OWASP-tietoturva.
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
- Jos match_score on 8–10, täytä application_tips-listaan 3 syvällistä ja käytännönläheistä vinkkiä hakemuskirjeeseen (2–3 virkettä per vinkki), jotka kytkevät ilmoituksen vaatimukset suoraan Aapelin näyttöihin ja neuvovat, millä kulmalla hakemus kannattaa kirjoittaa. Älä kirjoita valmista hakemuskirjettä. Jos match_score < 8, jätä lista tyhjäksi.
"""

QUICK_SCREEN_PROMPT = """
Teet nopean esiseulonnan työpaikkailmoituksille Aapeli Nilastolle (tuore IT-tradenomi, vahvuudet: Python, Playwright/QA, TS/React/Next/Node/Django, RPA, tekninen IT-tuki).
Arvioi JOKAINEN listattu ilmoitus asteikolla 1-10:
- 1-4: Selkeästi senior/lead/manager/arkkitehti (3-5+ v kokemus), ei-IT (esim. MEP/talotekniikka/rakennusautomaatio/myynti), tai vaatii ruotsia.
- 5-6: Entry-level/junior/trainee/IT-tuki, vieras teknologiapino tai rajatapaus/kryptinen otsikko, joka kannattaa tutkia tarkemmin.
- 7-10: Vahva osuma junior/trainee-rooliin (QA, testausautomaatio, Python, web/full-stack, RPA, IT-tuki).

Palauta pisteytys JOKAISELLE annetulle ID:lle. Ole mieluummin hieman salliva (anna 6) kuin liian tiukka kryptisten otsikoiden kohdalla.
"""


def _get_available_models() -> list[str]:
    now = time.time()
    available = [m for m in MODELS_TO_TRY if _MODEL_COOLDOWN_UNTIL.get(m, 0) <= now]
    return available if available else [MODELS_TO_TRY[0]]


def _generate_json_with_fallback(
    prompt: str,
    system_instruction: str,
    schema: Type[T],
    temperature: float = 0.2,
) -> T:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    last_error: Exception | None = None

    for model_name in _get_available_models():
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=temperature,
                ),
            )
            return schema.model_validate_json(response.text)
        except APIError as e:
            last_error = e
            if e.code in (429, 503):
                _MODEL_COOLDOWN_UNTIL[model_name] = time.time() + COOLDOWN_SECONDS
                print(
                    f"   [Varamalli] {model_name} palautti virheen ({e.code}), "
                    f"laitetaan jäähylle ({COOLDOWN_SECONDS // 60} min) ja kokeillaan seuraavaa..."
                )
            else:
                print(
                    f"   [Varamalli] {model_name} palautti virheen ({e.code}), kokeillaan seuraavaa..."
                )
            time.sleep(1)

    if last_error:
        raise last_error
    raise RuntimeError("Analyysi epäonnistui tuntemattomasta syystä.")


def quick_score_jobs(jobs: list[dict[str, str]]) -> dict[str, int]:
    """
    Esiseuloo listan ilmoituksia yhdellä batch-kutsulla.
    Jokaisessa dictissä tulee olla avaimet: 'id', 'title', 'snippet'.
    Palauttaa sanakirjan: {id: quick_score}.
    """
    if not jobs:
        return {}

    blocks = []
    for job in jobs:
        snippet = (job.get("snippet") or "")[:500].replace("\n", " ").strip()
        blocks.append(f"ID: {job['id']}\nOTSIKKO: {job['title']}\nKUVAUS: {snippet}")

    prompt = "Pisteytä seuraavat työpaikkailmoitukset:\n\n" + "\n\n---\n\n".join(blocks)
    result = _generate_json_with_fallback(
        prompt=prompt,
        system_instruction=QUICK_SCREEN_PROMPT,
        schema=BatchQuickEvaluation,
        temperature=0.1,
    )
    return {item.id: item.quick_score for item in result.scores}


def analyze_job(job_title: str, job_text: str) -> JobEvaluation:
    prompt = f"Arvioi seuraava työpaikkailmoitus:\n\nOTSIKKO: {job_title}\n\nILMOITUSTEKSTI:\n{job_text}"
    return _generate_json_with_fallback(
        prompt=prompt,
        system_instruction=SYSTEM_PROMPT,
        schema=JobEvaluation,
        temperature=0.2,
    )
