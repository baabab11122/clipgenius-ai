# Van web-app naar echte app (iOS en Android)

De studio is nu voorbereid om als **echte app** te bundelen met Capacitor. De app krijgt
dan een eigen icoon en startscherm, staat in de App Store of Play Store en werkt zonder
browserbalk. De video's worden nog steeds op een server verwerkt: een telefoon kan geen
FFmpeg draaien voor lange video's.

## Wat al klaar is

- De studio kan als **statische bundel** worden gebouwd (`npm run build:native`).
- Alle schermen gebruiken query-routes (`/projects?id=...`, `/clips?id=...`) zodat ze
  zonder Next-server in de app passen.
- De studio kan met een **externe backend** praten via `NEXT_PUBLIC_API_URL`.
- Media en downloads krijgen automatisch het juiste backend-adres.
- `capacitor.config.json` staat klaar met app-id `ai.clipgenius.app`.
- De service worker en installatieprompt worden in de native app overgeslagen.

## Wat je nodig hebt

- Een **permanente online backend** met HTTPS, bijvoorbeeld de Render-deploy uit
  [DEPLOY.md](../docs/DEPLOY.md). De tijdelijke Pinggy-link is niet geschikt: die verloopt.
- Voor iOS: een **Mac met Xcode**, een Apple Developer-account (99 dollar per jaar) en
  een iPhone om op te testen.
- Voor Android: **Android Studio**, een Google Play Developer-account (25 dollar eenmalig)
  en een Android-telefoon.
- Node.js **24 of nieuwer** voor de Capacitor-opdrachten.

## Stap 1 — statische app bouwen

```bash
cd frontend
npm install
NEXT_PUBLIC_API_URL=https://jouw-backend.onrender.com npm run build:native
```

Op Windows PowerShell:

```powershell
cd frontend
npm install
$env:NEXT_PUBLIC_API_URL="https://jouw-backend.onrender.com"; npm run build:native
```

De map `frontend/out/` bevat nu de complete app. Controleer dat `out/index.html` bestaat.

## Stap 2 — app-platform toevoegen

```bash
cd frontend
npm run cap:add:ios       # maakt frontend/ios
npm run cap:add:android   # maakt frontend/android
npm run cap:sync
```

`cap:add:ios` kan alleen op een Mac met Xcode. `cap:add:android` werkt ook op Windows of
Linux met Android Studio.

## Stap 3 — in Xcode of Android Studio openen

```bash
npm run cap:ios
npm run cap:android
```

### iOS

1. Kies in Xcode je **Team** bij *Signing & Capabilities*.
2. Zet de bundel-id desgewenst op je eigen domein.
3. Voeg aan `Info.plist` toe:
   - `NSCameraUsageDescription` — "Camera gebruiken om een video te uploaden."
   - `NSPhotoLibraryUsageDescription` — "Video's kiezen om clips van te maken."
4. Sluit de app aan op je iPhone en test uploaden, afspelen en downloaden.

### Android

1. Open het project in Android Studio en laat Gradle synchroniseren.
2. Voeg in `AndroidManifest.xml` de rechten voor camera en opslag toe als je die nodig hebt.
3. Bouw een debug-app op je telefoon of een release-bundel voor de Play Store.

## Stap 4 — publiceren

Een app in de store vraagt meer dan een werkende bundel:

- **App-icoon** van 1024×1024 en screenshots voor de store.
- **Privacybeleid** met een openbare URL. Zeg daarin dat video's naar je server gaan,
  hoe lang ze bewaard blijven en hoe iemand ze verwijdert.
- **App Store:** Apple beoordeelt of de app meer is dan een website in een jasje
  (richtlijn 4.2). Voeg native waarde toe, bijvoorbeeld delen via het deelmenu, opslaan
  in Foto's, offline concepten of meldingen. Een pure webwrapper wordt vaak afgekeurd.
- **Google Play:** een privacyverklaring, data safety-formulier en een ondertekende bundel.
- **Testen** op echte toestellen, verschillende schermformaten en een trage verbinding.

## Wat nog niet is gebouwd

- Echte native deel- en opslagknoppen (deelmenu, opslaan in Foto's). De huidige
  downloadlinks openen nog in de webweergave.
- Inloggen/accounts. De backend heeft alleen een optionele wachtwoordpoort voor de
  webversie; een app hoort een echt account- en tokensysteem te krijgen.
- Pushmeldingen, offline wachtrij en App Store-assets.

Dit zijn de volgende stappen zodra de online backend en de developer-accounts er zijn.
Zonder die accounts kan niemand een app in de App Store of Play Store publiceren.
