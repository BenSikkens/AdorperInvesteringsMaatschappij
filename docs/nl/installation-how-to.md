# Installeer en voer de doel-PC check uit

Deze handleiding legt uit hoe je kunt ontdekken of de legacy Windows 10 PC
de AEX app kan draaien. Hij sluit [taak 1](../../backlog/tasks/task-1%20-%20Confirm-the-target-PC.md)
("Confirm the target PC") af.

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
   AEX app - target PC check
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
