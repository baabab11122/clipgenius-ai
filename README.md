# ClipGenius AI

Een werkende AI-clippingstudio: plak een videolink (of upload een video), laat de app de
video analyseren en krijg automatisch bewerkte, verticale clips met ondertitels — klaar om te
publiceren op TikTok, YouTube Shorts en Instagram Reels.

Dit is geen statische demo. De backend downloadt echte video's, analyseert echte audio en
beeldwisselingen, knipt en rendert echte MP4's met FFmpeg, en slaat resultaten echt op.

## Snel online zetten (GitHub + Render)

Deze map is klaar om als GitHub-repository te gebruiken. Render bouwt en start de app
automatisch via `render.yaml`. Volg de stappen in
[START-HIER-GITHUB.txt](START-HIER-GITHUB.txt).

Lokaal starten zonder Node: `python launcher.py` (Windows: `Start ClipGenius.bat`).

## Wat de app doet

1. **Link invoeren** — een publieke video-URL, stream of upload.
2. **Video ophalen** — via yt-dlp (of het geüploade bestand).
3. **Analyseren** — audio-energie, stiltes, spraakdichtheid en beeldwisselingen.
4. **Momenten kiezen** — kandidaten krijgen een score van 0–100 en worden ontdubbeld.
5. **Monteren** — 9:16 crop, 1080×1920, ondertitels, audio-normalisatie en fades.
6. **Exporteren** — MP4 (H.264/AAC) per clip, SRT per clip, ZIP met alles.

De voortgang is per stap zichtbaar: *Video ophalen → Audio analyseren → Beste momenten
zoeken → Clips monteren → Clip exporteren*. Taken draaien asynchroon in een threadpool, dus
de website blijft bruikbaar tijdens het verwerken.

## AI versus heuristische modus

De app werkt altijd, ook zonder API-sleutel:

| Modus | Wat er gebeurt |
| --- | --- |
| **Heuristisch** (geen sleutel) | Echte audio-/stilte-/beeldanalyse. Scores op basis van hook, energie, dynamiek, spraakdichtheid, montagetempo en lengte. Geen transcriptie, geen AI-titels. |
| **AI** (met `OPENAI_API_KEY`) | Whisper-transcriptie met woordtijden, LLM-ranking van de kandidaten, AI-titels/hooks/beschrijvingen/hashtags en ondertitels met uitgelichte woorden. |

Als een AI-stap mislukt (geen tegoed, verkeerde sleutel, geen spraak) meldt de app dat
zichtbaar en gaat ze verder met wat wél echt gelukt is. Er worden nooit nepresultaten,
verzonnen citaten of nagespeelde clips getoond.

## Architectuur

```
frontend/                 Next.js 15 · React 19 · TypeScript · Tailwind
  app/                    dashboard, projectoverzicht, clip-editor, instellingen
  components/             kaarten, stappenbalk, formulieren, icons
  lib/                    typed API-client en formatters
backend/app/
  main.py                 FastAPI-app, CORS, /media static
  api.py                  REST-endpoints
  pipeline.py             ingest → transcript → analyse → render → opslag
  jobs.py                 threadpool voor lange taken
  media.py                FFprobe, silencedetect, scène-detectie, PCM-energie
  models.py               SQLAlchemy-modellen (projecten, clips, instellingen)
  services/ingest.py      URL-validatie + yt-dlp download
  services/transcribe.py  OpenAI audio-API, opgedeeld in chunks
  services/analyze.py     scoring, ontdubbeling en selectie
  services/render.py      crop, scale, ASS-ondertitels, loudnorm, thumbnails
  services/ai.py          ranking + metadata via chat-completions
  services/subtitles.py   cues, ASS met accentwoorden, SRT
backend/storage/          SQLite-database + mediabestanden (gitignored)
assets/fonts/             DejaVu-lettertypen voor ingebrande ondertitels
scripts/                  FFmpeg-installatie en dev-start
```

- **Database**: SQLite via SQLAlchemy (projecten, clips, instellingen).
- **Opslag**: lokale map `backend/storage/media/<project-id>/` met bron, clips, SRT's,
  thumbnails en tijdelijke audio. Verwijderen gebeurt via de API en een retentieklus.
- **Taken**: `ThreadPoolExecutor` met configureerbaar aantal workers.
- **Video**: FFmpeg 7 (libx264, AAC, libass, loudnorm, silencedetect).

## Snel starten (één klik)

Dubbelklik het bestand voor jouw systeem:

- **Windows** — `Start ClipGenius.bat`
- **macOS** — `Start ClipGenius.command` (eerste keer: rechtsklik → *Open*)
- **Linux** — `start.sh` (of `bash start.sh`)

De launcher doet eenmalig alles wat nog ontbreekt: `.env` aanmaken, FFmpeg
ophalen en Python-afhankelijkheden installeren. Daarna start hij de studio en de
verwerker in één proces en opent hij je browser. Node.js is hiervoor niet nodig.
Laat het venster open; stoppen doe je met Ctrl+C. Logs staan in `logs/`.

Vereisten: Python 3.10+. FFmpeg regelt de launcher zelf. Node.js is niet nodig
voor normaal gebruik; je hebt Node.js 24 alleen nodig voor ontwikkeling of voor
het bouwen van de iOS-/Android-app. Op Windows kun je Python eenvoudig
installeren met `Installeer Python.bat`.

## Op je telefoon

De launcher zet de studio standaard op je lokale netwerk. In het venster zie je een
telefoonlink en een QR-code:

1. Zet je telefoon op hetzelfde wifi-netwerk als je computer.
2. Scan de QR-code of open de getoonde link in je telefoonbrowser.
3. Zet de app op je beginscherm:
   - **iPhone/iPad (Safari):** Deel (⤴) → **Zet op beginscherm**.
   - **Android (Chrome):** menu (⋮) → **Toevoegen aan startscherm**.
4. Kies op je telefoon een video uit je galerij of neem er direct een op met
   **Opnemen**.

Je computer moet aan blijven staan: die doet het zware video- en AI-werk. De studio
is bereikbaar voor iedereen op dat netwerk, dus gebruik hem alleen in je eigen,
vertrouwde netwerk.

De app heeft een webmanifest, pictogrammen en een service worker, dus op **HTTPS**
kan hij als volledige PWA worden geïnstalleerd. Boven gewoon `http://` op je lokale
netwerk werkt op iPhone/Android meestal de snelkoppeling via *Zet op
beginscherm*; volledige installatie kan de browser daar weigeren. Wil je hem
onderweg gebruiken, host de backend dan op een server met HTTPS (bijv. een kleine
VPS of container) en zet `BACKEND_URL` daarop.

Handmatig kan ook:

## Installatie

Vereisten: Python 3.11+ en FFmpeg/FFprobe. Node.js 24 is alleen nodig voor
ontwikkeling en voor de native iOS-/Android-build.

1. **FFmpeg**

   ```bash
   # als je systeem package manager dat toelaat
   sudo apt-get install -y ffmpeg fonts-dejavu-core

   # of installeer een statische build in .tools/
   bash scripts/install-ffmpeg.sh
   ```

   Zet daarna in `.env`:

   ```env
   FFMPEG_BIN=.tools/ffmpeg
   FFPROBE_BIN=.tools/ffprobe
   ```

2. **Configuratie**

   ```bash
   cp .env.example .env
   ```

   AI is optioneel. Zonder sleutel draait de app in heuristische modus.

3. **Backend**

   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r backend/requirements.txt
   ```

4. **Frontend**

   ```bash
   cd frontend
   npm install
   ```

5. **Starten**

   ```bash
   bash scripts/dev.sh
   ```

   Of apart:

   ```bash
   .venv/bin/uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
   cd frontend && npm run dev -- --hostname 0.0.0.0 --port 3000
   ```

   Open <http://localhost:3000>. De frontend proxyt `/api` en `/media` server-side naar de
   backend (`BACKEND_URL`, standaard `http://127.0.0.1:8000`).

   Of gebruik de one-click launcher: `python launcher.py` (of dubbelklik het
   startbestand). Die kiest vrije poorten, start alles en opent de browser.

## Configuratievariabelen

| Variabele | Standaard | Betekenis |
| --- | --- | --- |
| `OPENAI_API_KEY` | leeg | Activeert transcriptie, AI-ranking en AI-metadata. |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | Werkt met OpenAI-compatibele providers. |
| `LLM_MODEL` | `gpt-4o-mini` | Model voor ranking/metadata. |
| `TRANSCRIPTION_MODEL` | `whisper-1` | Spraakherkenning. |
| `FFMPEG_BIN` / `FFPROBE_BIN` | `ffmpeg` / `ffprobe` | Pad naar de binaries. |
| `FONTS_DIR` | `assets/fonts` | Lettertypen voor libass. |
| `STORAGE_DIR` | `backend/storage` | Database en mediabestanden. |
| `MAX_SOURCE_SECONDS` | `10800` | Maximale videoduur (3 uur). |
| `MAX_UPLOAD_MB` | `2048` | Maximale uploadgrootte. |
| `MAX_CONCURRENT_JOBS` | `2` | Parallelle verwerkingen. |
| `TRANSCRIPTION_CHUNK_SECONDS` | `900` | Chunkgrootte voor transcriptie. |
| `RETENTION_HOURS` | `72` | Opruimen van oude projecten. |
| `DEFAULT_CLIP_COUNT` | `10` | Standaardaantal clips. |
| `YTDLP_COOKIES_FILE` | leeg | Optioneel cookies-bestand voor bronnen met login. |
| `ALLOWED_ORIGINS` | `*` | CORS-origins. |

## API

| Methode | Pad | Doel |
| --- | --- | --- |
| GET | `/api/health` | Status |
| GET | `/api/config` | AI-/mediastatus en limieten |
| GET | `/api/projects` | Projecten |
| POST | `/api/projects` | Project starten vanaf link |
| POST | `/api/projects/upload` | Project starten vanaf upload |
| GET | `/api/projects/{id}` | Project + voortgang |
| POST | `/api/projects/{id}/retry` | Mislukt project opnieuw starten |
| POST | `/api/projects/{id}/regenerate` | Opnieuw selecteren/monteren |
| DELETE | `/api/projects/{id}` | Project en clips verwijderen |
| GET | `/api/projects/{id}/clips` | Clips |
| GET | `/api/projects/{id}/download` | ZIP met clips, SRT's en metadata |
| GET | `/api/clips/{id}` | Clip |
| PATCH | `/api/clips/{id}` | Tijden, cues, stijl, reframe, metadata |
| POST | `/api/clips/{id}/rerender` | Clip opnieuw renderen |
| DELETE | `/api/clips/{id}` | Clip verwijderen |
| GET | `/api/clips/{id}/download` | MP4 |
| GET | `/api/clips/{id}/subtitles` | SRT |
| GET/PATCH | `/api/settings` | Standaardinstellingen |
| GET | `/api/usage` | Gebruik en opslag |

Interactieve API-docs: <http://localhost:8000/docs>.

## Tests

```bash
cd backend
../.venv/bin/python -m pytest -q
```

De tests maken een echte testvideo met FFmpeg, testen cue-opbouw, momentdetectie, een
volledige 1080×1920-render met ingebrande ondertitels, en de HTTP-workflow van upload tot
download (MP4 + ZIP). Zonder `OPENAI_API_KEY` controleren ze ook dat er eerlijk een 404
voor ondertitels terugkomt als er geen transcript is.

## YouTube blokkeert downloads ("Sign in to confirm you're not a bot")

YouTube blokkeert soms geautomatiseerde downloads vanaf datacenter-IP's, ook als de
link publiek is. De app toont die fout eerlijk en bewaart het project als mislukt, zodat
je het opnieuw kunt proberen. Oplossingen:

1. **Upload het videobestand** in de app. Dit werkt altijd zolang jij het bestand mag
   verwerken, en gebruikt dezelfde echte analyse- en renderpipeline.
2. **Gebruik cookies uit je eigen, ingelogde browsersessie.** Exporteer een
   Netscape `cookies.txt` met een cookies-exportextensie, of vanaf je eigen machine:

   ```bash
   # voorbeeld: cookies uit Firefox halen voor yt-dlp
   yt-dlp --cookies-from-browser firefox --cookies cookies.txt --simulate "https://youtu.be/VIDEO_ID"
   ```

   Zet daarna in `.env`:

   ```env
   YTDLP_COOKIES_FILE=/pad/naar/cookies.txt
   ```

   Herstart de backend en klik in de app op **Opnieuw proberen** bij het project.
3. **Draai de app lokaal** op je eigen computer. Vanaf een gewoon thuisnetwerk laat
   YouTube downloads meestal wel toe.

Gebruik alleen bronnen en cookies waartoe je toegang hebt en die je volgens de
platformvoorwaarden mag verwerken. De app omzeilt geen DRM of toegangsbeveiliging.

## Wat bewust niet is gebouwd

- **Visionmodel / actieve sprekertracking** — niet geconfigureerd. Reframing is
  middelgericht (of links/rechts per clip); er wordt niet beweerd dat gezichten worden gevolgd.
- **Muziekbibliotheek** — geen rechtenvrije muziek ingebouwd. Audio wordt genormaliseerd,
  optioneel ontruist, maar er wordt geen muziek toegevoegd.
- **Accounts en abonnementen** — er is geen login; dit is een single-user studio. De app is
  in de ontwikkelfase gratis; er is geen betaalscherm en er worden geen credits afgetrokken.
  `/api/usage` meldt dit expliciet. Een gebruikersmodel kan later op dezelfde
  project-/clipmodellen worden gebouwd.
- **Jump cuts en automatische zooms** — niet toegevoegd; het knippen gebeurt op
  spraak-/stiltegrenzen en de montage bestaat uit crop, fades, ondertitels en audio.
- **Caption-presets met handmatige kleurkiezer per cue** — er zijn vier stijlen en een
  accentkleur per project; losse cue-kleuren zijn niet apart instelbaar.
- **Externe opslag/queue** — opslag is lokaal en taken draaien in-process. Voor productie
  zijn een object store en externe jobqueue aan te raden; de services zijn daarop voorbereid.

## Rechten en veiligheid

- Verwerk alleen video's waartoe je toegang hebt en die volgens de bronvoorwaarden mogen
  worden verwerkt.
- De app omzeilt geen DRM, betaalmuren of toegangsbeperkingen.
- URL's naar lokale/privéadressen worden geweigerd; uploads worden op grootte en
  geldigheid gecontroleerd met FFprobe.
- API-sleutels staan uitsluitend server-side in `.env` en komen nooit in de frontend of
  in de repository.
- Bij een geblokkeerde of onbereikbare bron toont de app de fout van de bron; er wordt niets
  verzonnen.

## Online delen

GitHub Pages kan deze app niet draaien: dat host alleen statische bestanden, terwijl de app
FFmpeg en een Python-verwerker nodig heeft. Wil je toch een HTTPS-link voor je telefoon,
zie [docs/DEPLOY.md](docs/DEPLOY.md): daar staan de stappen voor je eigen computer,
voor GitHub + Render (één Docker-container) en voor het laten verwerken van je video in deze chat.

## Echte app voor iOS en Android

De studio is voorbereid op een native app met Capacitor. Zie
[frontend/NATIVE.md](frontend/NATIVE.md) voor de bouwstappen, de eisen van Apple en Google
en wat nog ontbreekt (native delen/opslaan, accounts en store-assets).
