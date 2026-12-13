# Job Hunt Automator 🎯

Automaattinen työnhakuputki, joka hakee työpaikkailmoituksia Duunitorista, arvioi niiden sopivuuden hakijan profiiliin **Google Gemini API:n** avulla, lähettää parhaat osumat pistejärjestyksessä **Discordiin** ja luo huippuosumille räätälöidyt hakemusluonnokset.

## ✨ Ominaisuudet

- **Automaattinen skraappaus (Playwright + BeautifulSoup):** Hakee ilmoitukset omasta Duunitorin hakuvahdista ja suodattaa jo käsitellyt paikat (`data/seen_jobs.json`).
- **Tekoälypohjainen sopivuusanalyysi (Gemini + Pydantic):** Pisteyttää ilmoitukset asteikolla 1–10 hakijan osaamisen ja kriteerien perusteella, poimii keskeiset vaatimukset, myyntivaltit sekä mahdolliset riskitekijät.
- **Hallittu eräajo & Discord-ilmoitukset:** Tutkii ilmoitukset pienissä erissä (oletuksena 25 kpl/ajo) työnhaun kuormituksen vähentämiseksi ja lähettää osumat Discordiin parhaasta huonoimpaan.
- **Hakemusluonnokset huippuosumille:** Luo automaattisesti räätälöidyn Markdown-hakemusluonnoksen (`data/drafts/`) paikoille, jotka saavat vähintään 8/10 pistettä.

---

## 🛠️ Vaatimukset

- Python 3.11+
- Google Gemini API -avain (Google AI Studio)
- Discord-palvelimen kanavakohtainen Webhook URL

---

## 🚀 Käyttöönotto

### 1. Kloonaa repositorio ja luo virtuaaliympäristö

Kloonaa repositorio koneellesi, siirry projektin juurikansioon ja luo sekä aktivoi Pythonin virtuaaliympäristö (`.venv`).

```bash
git clone https://github.com/aapelinilasto47/jobhunt-automation
cd job-hunt-automator

python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate
```

### 2. Asenna riippuvuudet ja Playwright-selain

Asenna projektin vaatimat kirjastot `requirements.txt`-tiedostosta ja lataa Playwrightin Chromium-selain.

```bash
pip install -r requirements.txt
playwright install chromium
```

### 3. Määritä ympäristömuuttujat (`.env`)

Kopioi `.env.example` nimelle `.env` ja täytä omat avaimesi:

```bash
cp .env.example .env
```

- `GEMINI_API_KEY` – Oma Google AI Studion API-avaimesi
- `DISCORD_WEBHOOK_URL` – Oman Discord-kanavasi Webhook-osoite

### 4. Räätälöi oma hakijaprofiili ja hakuvahti

Ennen ensimmäistä ajoa päivitä omat tietosi seuraaviin kohtiin (tiedostoissa on `JOS ET OLE AAPELI` -kommentit ohjaamassa oikeaan kohtaan):

1. **`src/duunitori_scraper.py`:** Vaihda `BASE_SEARCH_URL`-muuttujaan oma Duunitorin hakuvahdin osoite (valitse Duunitorissa haluamasi alat ja sijainnit ja kopioi osoiterivin URL).
2. **`src/analyzer.py`:** Päivitä `SYSTEM_PROMPT`- ja `COVER_LETTER_PROMPT`-muuttujiin oma koulutuksesi, työkokemuksesi, teknologiaosaamisesi sekä mahdolliset ehdottomat kriteerit.
3. **`src/main.py`:** Säädä halutessasi pisterajoja (`MIN_SCORE_TO_NOTIFY`, `MIN_SCORE_FOR_DRAFT`) ja päivittäistä eräkokoa (`DAILY_BATCH_LIMIT`).

---

## ▶️ Käyttö

Aja pääohjelma (`src.main`) aina projektin **juurikansiosta**.

### Mitä ajon aikana tapahtuu?

1. Skripti hakee uudet ilmoitukset (tai lukee tallennetusta `data/scraped_leads.json`-varmuuskopiosta, jos sellainen on luotu).
2. Tekoäly arvioi enintään `DAILY_BATCH_LIMIT` kappaletta ilmoituksia.
3. Vähintään `8/10` pistettä saaneille paikoille tallennetaan hakemusluonnos kansioon `data/drafts/`.
4. Kaikki vähintään `6/10` pistettä saaneet ilmoitukset lähetetään Discordiin pistejärjestyksessä.
5. Käsitellyt URL-osoitteet tallennetaan tiedostoon `data/seen_jobs.json`, jotta samoja paikkoja ei käsitellä uudelleen.

---

## 📁 Projektin rakenne

- **`data/`** – Paikallinen data (ei Git-seurannassa)
  - **`drafts/`** – Generoidut hakemusluonnokset (`.md`)
  - **`seen_jobs.json`** – Käsitellyt ilmoituslinkit
  - **`scraped_leads.json`** – Valinnainen varmuuskopio linkeistä
- **`src/`** – Lähdekoodi
  - **`main.py`** – Pääohjelma ja työnkulun orkestrointi
  - **`duunitori_scraper.py`** – Hakutulosten linkkien keräys
  - **`scraper.py`** – Yksittäisen ilmoitussivun tekstin poiminta
  - **`analyzer.py`** – Gemini-arviointi ja hakemusluonnokset
  - **`notifier.py`** – Discord Webhook -ilmoitukset
- **`tests/`** – Yksikkö- ja integraatiotestit
- **`.env.example`** – Mallipohja ympäristömuuttujille
- **`.gitignore`** – Gitin ohitettavat tiedostot ja kansiot
- **`requirements.txt`** – Python-riippuvuudet
- **`README.md`** – Projektin ohjeistus
