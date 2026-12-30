# Installeer de app en controleer de doel-PC

Deze handleiding legt uit hoe je kunt ontdekken of de legacy Windows 10 PC
de AI-mij app kan draaien, en daarna hoe je de app erop installeert als je alleen de
GitHub-repository hebt. Het eerste deel sluit taak 1 ("Confirm the target PC", in
`backlog/tasks/`, dat alleen lokaal bestaat) af; de rest gaat over het
installatieprogramma en wat je terug moet melden (taken 24, 25 en 32).

## Wat je nodig hebt

- De doel Windows 10 PC.
- Een USB stick, of een andere manier om een bestand erop te kopiëren (email, netwerk share).
- Ongeveer 2 minuten.

Er is geen administrator wachtwoord nodig. Het script leest alleen systeeminformatie;
het wijzigt niets.

## Het script

[`scripts/check-target-pc.ps1`](../../scripts/check-target-pc.ps1) is een PowerShell
script. PowerShell is ingebouwd in Windows 10, dus er hoeft niets geïnstalleerd te worden.

Het rapporteert vier dingen:

| Wat | Waarom het belangrijk is |
|---|---|
| Architectuur (32-bit of 64-bit) | PySide6 is alleen 64-bit. Een 32-bit PC heeft PyQt5 nodig in plaats daarvan. |
| Totaal RAM | Helpt beoordelen of de PC Qt en grote grafieken aankan. |
| Windows 10 versie en build | Qt 6 heeft Windows 10 1809 (build 17763) of nieuwer nodig. |
| Verdict | Een aanbeveling in gewone taal: PySide6 of PyQt5. |

## Voer het uit op de doel-PC

1. Kopieer `check-target-pc.ps1` naar de PC (bijvoorbeeld naar `C:\Temp\`).
2. Open het Start menu, typ `PowerShell`, en open **Windows PowerShell**.
3. Plak dit commando, vervang het pad als je een andere folder gebruikte:

   ```powershell
   powershell -ExecutionPolicy Bypass -File C:\Temp\check-target-pc.ps1
   ```

   De `-ExecutionPolicy Bypass` flag is nodig omdat PowerShell scripts
   standaard worden geblokkeerd. Hij geldt alleen voor deze ene run; hij wijzigt geen settings.

4. Lees de output. Hij ziet er zo uit:

   ```
   AI-mij app - target PC check
   =========================

   Operating system : Microsoft Windows 10 Pro
   Version          : 22H2 (build 19045)
   Architecture     : 64-bit
   Total RAM        : 8.0 GB

   Verdict
   -------
   64-bit Windows 10 build 19045 - PySide6 (Qt 6) should work.
     Next step: install a hello-world PySide6 window to confirm.
   ```

## Leg het resultaat vast

Schrijf de vier waarden (architectuur, RAM, Windows versie, build) naar
[AEX-design-decisions.md](../../AEX-design-decisions.md), in de "Open questions"
sectie. Werk dan de Qt binding beslissing (PySide6 of PyQt5) bij in hetzelfde
bestand en in [AGENTS.md](../../AGENTS.md).

Als het verdict PyQt5 zegt, is die beslissing nu gemaakt. Als het PySide6 zegt, is
de volgende stap een hello-world PySide6 venster op deze PC om te bevestigen dat Qt 6 werkt met
de geïnstalleerde graphics drivers.

## Haal het installatieprogramma van GitHub

Het installatieprogramma wordt door GitHub gebouwd (de `build` workflow, zie [Building](building.md)), dus met alleen de GitHub-repository haal je het daar op. Doe dit op elke PC met een browser; het bestand is ongeveer zo groot als het programma (enkele honderden MB gezipt).

1. Open de repository op GitHub, dan het tabblad **Actions**, dan de workflow **build**.
2. Open de laatste run op `main` met een groen vinkje. Als de laatste run rood is, of er geen is, druk dan op **Run workflow** (branch `main`) en wacht ongeveer 10 minuten. Als hij faalt, open de run en bewaar het logboek van de mislukte stap.
3. Scroll onderaan naar **Artifacts** en download **AI-mij-Setup**. GitHub vraagt je in te loggen om artifacts te downloaden, en een artifact verloopt standaard na 90 dagen, dus draai de workflow opnieuw als hij oud is.
4. Pak het uit. Erin zit `AI-mij-Setup-<version>.exe`. Kopieer het naar de doel-PC.

Als het installatieprogramma wordt geblokkeerd, download dan het artifact **AI-mij-windows**: de gewone programmamap. Pak hem ergens uit en start `AI-mij.exe`, zonder installatie. Dat laat ook zien of de app überhaupt draait, los van het installatieprogramma.

## Installeer de app

1. Dubbelklik het setup-bestand. Windows kan een blauwe **SmartScreen**-waarschuwing tonen omdat het installatieprogramma niet is ondertekend. Klik **More info**, daarna **Run anyway**. Als een antivirusprogramma het bestand in quarantaine zet, schrijf op welk programma en wat het zegt (taak 25).
2. Er is geen administrator-wachtwoord nodig. De app komt in `%LOCALAPPDATA%\Programs\AI-mij`, met een Startmenu-item **AI-mij** en een optionele bureaubladsnelkoppeling (niet aangevinkt). Staat er een oudere versie die AexApp heet, dan wordt die vervangen en blijft zijn map, `Programs\AexApp`, in gebruik; je data blijft bewaard.
3. Laat "Start AI-mij" aangevinkt op de laatste pagina, of start hem vanuit het Startmenu.

## Eerste start

- Het installatieprogramma van GitHub heeft geen voorgevulde database (de data is alleen voor persoonlijk gebruik, zie [Building](building.md)), dus een welkomstscherm biedt aan de hele geschiedenis van elk instrument te downloaden. De PC heeft hiervoor internet nodig, en het duurt even. Druk op "Download history" en laat de voortgangsbalk afmaken.
- Daarna werkt de app offline op de opgeslagen data en haalt hij bij elke start de ontbrekende dagen op.
- Je data staat in `%APPDATA%\AexApp`: `prices.db`, `settings.json` en `aexapp.log`. Plak dat pad in de adresbalk van Verkenner om het te openen. Het installatieprogramma raakt deze map nooit aan.

## Wat te controleren en te melden

1. De startpagina opent. Druk op **Indices** en dan op **AEX**: de tabel vult zich met koersen.
2. Dubbelklik een aandeel: een grafiekvenster opent met kaarsen en volume.
3. Druk "Advanced" en vink een paar indicators aan: ze worden getekend en het venster blijft reageren.
4. Sluit de app en open hem opnieuw: de keuzes zijn er nog.
5. Upgrade: als er een nieuwer installatieprogramma is, voer het uit over het oude heen. De opgeslagen geschiedenis is er nog.
6. Verwijder via Settings, Apps, **AI-mij**. Aan het eind vraagt hij "Also remove your stored prices, settings and log?" met **No** als standaard. Antwoord No en controleer dat `%APPDATA%\AexApp` er nog is.

Meld terug (dit sluit taken 1, 24, 25 en 32 af):

- De vier waarden uit de PC-check.
- Of er een SmartScreen- of antiviruswaarschuwing verscheen, en van welk programma.
- Of stap 1 tot 4 werkten, met eventuele foutteksten of een schermafbeelding.

## Probleemoplossing

**"Execution of scripts is disabled"**
: Gebruik de `-ExecutionPolicy Bypass` flag zoals hierboven getoond.

**"The term 'Get-CimInstance' is not recognized"**
: Deze PC heeft misschien PowerShell 2.0. Voer dit in plaats daarvan uit:

  ```powershell
  powershell -ExecutionPolicy Bypass -Command "systeminfo"
  ```

  Zoek naar "System Type" (architectuur) en "OS Name" (versie). Schrijf die
  twee waarden op; RAM staat vermeld onder "Total Physical Memory".

**De grafieken zijn leeg of vervormd**
: Vink "Software rendering (for old graphics drivers)" aan in het hoofdvenster en start de app opnieuw.

**De app start niet**
: Start `AI-mij.exe` vanuit `%LOCALAPPDATA%\Programs\AI-mij` en lees de laatste regels van `%APPDATA%\AexApp\aexapp.log`. Meld ze samen met het Windows-buildnummer uit de PC-check.

**De eerste download stopt of mislukt**
: Controleer de internetverbinding en druk op "Update now" in het hoofdvenster om verder te gaan. Yahoo kan verzoeken beperken; wacht een paar minuten en probeer opnieuw. De app blijft werken met wat is opgeslagen.
