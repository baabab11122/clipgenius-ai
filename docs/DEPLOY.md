# Online zetten (GitHub, Render of je eigen computer)

De app bestaat uit twee delen die altijd samen moeten draaien:

- de **studio** (de website die je op je telefoon ziet);
- de **verwerker** (Python + FFmpeg die video's downloadt, analyseert, knipt en rendert).

Daarom werkt **GitHub Pages niet**: dat host alleen losse, statische bestanden. Het kan geen Python, geen FFmpeg en geen achtergrondtaken draaien. Zet je alleen de studio op GitHub Pages, dan kun je wel schermen zien, maar geen enkele video verwerken.

Er zijn drie werkende routes.

## 1. Op je eigen computer (snelst, gratis)

1. Download [ClipGenius-AI.zip](../files/ClipGenius-AI.zip) en pak hem uit.
2. Start met `Start ClipGenius.bat` (Windows), `Start ClipGenius.command` (Mac) of `bash start.sh` (Linux).
3. De eerste keer worden FFmpeg en de afhankelijkheden opgehaald.
4. Het venster toont een link en QR-code voor je telefoon op hetzelfde wifi.
5. Zet de app op je beginscherm: **Deel → Zet op beginscherm** (iPhone) of **menu → Toevoegen aan startscherm** (Android).

Laat het venster open; met `Ctrl+C` stop je alles.

## 2. Online via GitHub + Render (HTTPS-link, ook buitenshuis)

Dit is de route als je de app vanaf je telefoon wilt gebruiken zonder je computer aan te zetten. Je hebt een GitHub- en een Render-account nodig.

### Stap 1 — project naar GitHub

1. Maak op [github.com](https://github.com) een account en daarna een **nieuwe, lege repository** (bijvoorbeeld `clipgenius-ai`).
2. Zet de uitgepakte map in die repository:
   - met **GitHub Desktop**: *Add local repository* → de map kiezen → *Publish repository*;
   - of via de terminal:
     ```bash
     git init
     git add .
     git commit -m "ClipGenius AI"
     git branch -M main
     git remote add origin https://github.com/<jouw-naam>/clipgenius-ai.git
     git push -u origin main
     ```
3. Controleer dat `Dockerfile`, `render.yaml` en de mappen `backend/`, `frontend/` en `assets/` in de repository staan.

### Stap 2 — deployen op Render

1. Maak een account op [render.com](https://render.com) en koppel je GitHub-account.
2. Kies **New → Blueprint**, kies je repository en bevestig.
3. Render leest `render.yaml`, bouwt de Docker-image (inclusief FFmpeg en lettertypen) en start de app.
4. Na de deploy krijg je een **HTTPS-adres** zoals `https://clipgenius-ai.onrender.com`. Open dat op je telefoon en zet het op je beginscherm.
5. Bij de eerste keer vraagt de browser om een gebruikersnaam en wachtwoord. Die heeft Render aangemaakt bij `ACCESS_PASSWORD` (te vinden bij *Environment*). Gebruikersnaam is `clipgenius`.
6. Optioneel: zet `OPENAI_API_KEY` bij *Environment* voor transcriptie en AI-titels. Zonder sleutel werkt de app in heuristische modus.

### Beperkingen van het gratis plan

- De app slaapt na enige tijd zonder bezoek; de eerste keer laden duurt dan langer.
- De gratis machine heeft weinig geheugen. Korte en middelgrote video's lukken; lange of zware video's kunnen mislukken.
- De opslag is tijdelijk: na een herstart of nieuwe deploy zijn je projecten en clips weg. Download je clips daarom meteen.
- Voor blijvende opslag en zwaardere video's heb je een betaald plan met een schijf nodig (zie de uitgecommentarieerde `disk:` in `render.yaml`).

## 3. Laat mij je video verwerken

Stuur je videobestand hier in de chat. Ik draai dezelfde pipeline in deze werkruimte en geef je de clips als MP4 met SRT terug. Je hoeft dan niets te installeren of te hosten.

## Veiligheid en afspraken

- Een publiek adres met alleen een wachtwoord is bedoeld voor eigen gebruik. Deel het wachtwoord niet en zet geen gevoelige video's op een openbare instantie.
- Verwerk alleen video's waarvoor je toestemming hebt. De app omzeilt geen DRM en gebruikt geen accounts, credits of betaalde bronnen.
- Zet nooit je API-sleutels in de repository; gebruik de omgevingsvariabelen van Render of je eigen `.env`.
