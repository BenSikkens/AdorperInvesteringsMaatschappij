# De verpakte app bouwen

De app wordt verpakt met PyInstaller in **one-folder** modus (minder antivirus false positives dan one-file). Het resultaat is de folder `dist/AI-mij/` met `AI-mij.exe` (op Windows) en zijn libraries. Het installatieprogramma (`AI-mij-Setup-<versie>.exe`, gebouwd met Inno Setup) wrapt die folder; zie [Het installatieprogramma](#het-installatieprogramma).

PyInstaller kan niet cross-compilen: bouw op het besturingssysteem waarvoor je bouwt.

## Bouwen op GitHub (Windows)

`.github/workflows/build.yml` bouwt op een `windows-latest` runner wanneer `main` wordt gepusht, wanneer een tag `v*` wordt gepusht, of wanneer je hem met de hand start (Actions tab, "build", "Run workflow"). Hij voert de self-check uit op het gebouwde programma en houdt `dist/AI-mij/` als artifact `AI-mij-windows`. Download het van de run pagina, pak het uit en start `AI-mij.exe`. Daarna bouwt hij de installer met Inno Setup, probeert die uit (installeren, upgraden, verwijderen; zie [Het installatieprogramma](#het-installatieprogramma)) en houdt hem als artifact `AI-mij-Setup`.

GitHub heeft geen hosted Windows 10 runner; `windows-latest` is een recente Windows Server. Of de build start op de echte Windows 10 PC wordt gecontroleerd in taak 32.

## Met de hand bouwen

Op een Windows machine (PowerShell), of op Linux/macOS voor een lokale try-out:

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python -m pip install -e . --no-deps
.venv/bin/python scripts/build.py
```

Op Windows gebruik je `.venv\Scripts\python` in plaats van `.venv/bin/python`.

`scripts/build.py` verwijdert `build/` en `dist/`, voert PyInstaller uit met `packaging/aexapp.spec`, en start dan het gebouwde programma met `--self-check`. De self-check opent het hoofdvenster en een kaartvenster offscreen op een tijdelijke database met de meegeleverde instrumentenlijst, zonder netwerk, en eindigt met 0 als dat werkt. Een verpakte app zonder console kan niet printen, dus de exit code is het rapport.

## Wat de spec doet

Hij geeft `AI-mij.exe` het pictogram `src/aexapp/data/logo/AI-mij.ico` (op Windows), en het installatiescript gebruikt hetzelfde bestand voor het setupprogramma.

De logo-afbeeldingen en het lettertype van de koppen (met zijn licentie) zijn databestanden van het pakket en worden met de rest verzameld.

- Entry script: `packaging/launch.py`, die `aexapp.app.main` aanroept.
- Bevat de meegeleverde `instruments.csv` en de datafiles van `yfinance`, `certifi` en `curl_cffi` (de certificate bundle is nodig voor HTTPS).
- Bevat `packaging/seed/prices.db` als `seed/prices.db` wanneer dat bestand bestaat (zie [Een prefilled database](#een-prefilled-database-optioneel)).
- One-folder, geen consolevenster, UPX uit.
- De database, log en settings van de gebruiker gaan nog steeds naar de per-gebruiker datafolder, nooit in de programmfolder.

## Het installatieprogramma

`packaging/installer.iss` is een Inno Setup script dat `dist/AI-mij/` wrapt in `dist/installer/AI-mij-Setup-<versie>.exe` (de versie is `aexapp.__version__`). Bouw het op Windows na de app build:

```
python scripts/build.py
python scripts/build_installer.py
python scripts/test_installer.py
```

`build_installer.py` heeft Inno Setup 6.3 of nieuwer nodig (`choco install innosetup`); hij vindt `ISCC.exe` via de PATH, de `ISCC` variabele of de standaard folders, en op Linux en macOS legt hij alleen uit dat het installatieprogramma Windows-only is (exit code 2). De `build` workflow op GitHub doet alle drie de stappen en houdt het installatieprogramma als artifact `AI-mij-Setup`.

Wat het installatieprogramma doet:

- **Per gebruiker, geen administrator:** het installeert naar `%LOCALAPPDATA%\Programs\AI-mij`, heeft 64-bit Windows 10 of nieuwer nodig en niets anders geïnstalleerd (Python en Qt zitten in de folder).
- **Snelkoppelingen:** een Start menu entry `AI-mij`, en een optionele desktop-snelkoppeling (standaard uitgevinkt). Aan het eind biedt hij aan de app te starten.
- **Upgrade en herinstalleren:** het installatieprogramma heeft een vaste `AppId`, dus een nieuwere setup vervangt het geïnstalleerde programma ter plaatse (en vraagt een draaiende kopie te sluiten). Je data staat in `%APPDATA%\AexApp` (`prices.db`, `settings.json`, `aexapp.log`), die het installatieprogramma nooit aanraakt, dus opgeslagen historie en settings overleven.
- **De naam:** het geïnstalleerde programma is `AI-mij.exe` en de lijst met geïnstalleerde programma's toont "AI-mij (Adorper Investerings Maatschappij)". De app heette eerder `AexApp`: installeren over die versie vervangt hem (dezelfde `AppId`) en verwijdert `AexApp.exe` en de snelkoppelingen `AexApp`. Zo'n upgrade houdt de oude naam van de programmamap. De datamap heet nog steeds `AexApp`, dus er gaat niets verloren.
- **Uninstall:** verwijdert de programmfolder en snelkoppelingen. Aan het eind vraagt hij "Ook je opgeslagen prijzen, settings en log verwijderen?" met **No** als standaard; een silent uninstall verwijdert de data nooit.

`scripts/test_installer.py` probeert dit voor echt op de machine waarop hij draait: silent install in een tijdelijke folder, `--self-check` van het geïnstalleerde programma, een tweede install eroverheen met stand-in data in de datafolder, dan uninstall, en controleert dat het programma en de snelkoppeling weg zijn en de data er nog staat. Hij weigert te draaien als de datafolder al bestaat, zodat hij nooit echte data kan aanraken.

`python scripts/examples/installer_plan.py` print dit plan op elk systeem.

## Een prefilled database (optioneel)

Zonder hulp downloadt de eerste start de hele historie van elk instrument, wat even duurt (en netwerk nodig heeft). Het installatieprogramma kan een **seed database** meenemen zodat de eerste start direct data toont:

```
python -m aexapp.seed build        # ongeveer 40 seconden, heeft netwerk nodig; schrijft packaging/seed/prices.db (ongeveer 39 MB)
python scripts/build.py            # de spec verpakt het als seed/prices.db als het bestand bestaat
python scripts/build_installer.py
```

De build print `Starting database (seed): included ...` of `not included`. Regels:

- **Alleen wanneer er geen bestaat:** bij start kopieert de app de seed naar de datafolder alleen als er geen `prices.db` is. Hij raakt een bestaande database nooit aan, dus herinstalleren of upgraden bewaart de historie die je hebt. De kopie wordt eerst gecontroleerd (hij moet openen en prijzen bevatten) en aan het eind op zijn plek gezet; een ontbrekende of beschadigde seed wordt gelogd en genegeerd, en de app downloadt zijn historie zoals voorheen.
- **Dan haalt hij in:** de normale refresh bij start haalt de dagen op sinds de seed is gemaakt.
- **Incomplete seeds worden nooit bewaard:** als elk instrument het downloaden niet lukt, verwijdert `python -m aexapp.seed build` het bestand en eindigt met 1; wacht een paar minuten (Yahoo rate limits) en voer het opnieuw uit.
- **Houd het privaat:** de seed is Yahoo-data, die alleen voor persoonlijk gebruik is. De GitHub `build` workflow maakt daarom **niet** een seed, en zijn installer artifact bevat er geen. Bouw de seed zelf en houd een installer die hem bevat voor jezelf; `packaging/seed/` is git-ignored (`*.db`).
- **Check:** de self-check van een build die een seed bevat installeert hem ook in een tijdelijke folder en faalt als hij niet gebruikt kan worden.

## Bekende beperkingen

- De folder is groot (een paar honderd MB) omdat hij de hele PySide6, pandas en numpy bevat. Trimmen komt later.
- Alleen de Linux build is hier uitgevoerd. Het Windows resultaat is de eerste run van de workflow.
- Het installatie script en zijn check konden niet op Linux worden uitgevoerd: de eerste echte run is de `build` workflow op GitHub (en dan de doel-PC, taak 32). Tests controleren alleen de regels van het script (datafolder naam, per-gebruiker install, defaults van de uninstall vraag) en de build helper.
- Het installatieprogramma is niet ondertekend, dus Windows SmartScreen kan bij de eerste run waarschuwen; zie taak 25 (antivirus check).
