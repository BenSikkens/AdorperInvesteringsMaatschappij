# Aan de slag

## Vereisten

- Python 3.11 of nieuwer (ontwikkeld op 3.15). Windows 10 of nieuwer, macOS of Linux; de app en zijn tests draaien op alle drie.
- Op Linux heeft Qt een paar systeembibliotheken nodig bij het draaien van de UI-tests (`libegl1`, `libxkbcommon0`); op een desktop-installatie zijn ze normaal aanwezig.
- Een internetverbinding voor de live controles (`pip install`, Yahoo-data). De geautomatiseerde tests hebben geen netwerk nodig.

## Installeren

Linux en macOS (identiek), vanuit de projectroot:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip install -e . --no-deps
```

Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pip install -e . --no-deps
```

`requirements-dev.txt` bevat vastgezette versies. De pins zijn gegenereerd op Linux met Python 3.15, dus installeren op Windows of een andere Python-versie kan mislukken; als dat zo is, meld het dan, want de pins moeten worden opnieuw gegenereerd.

In de onderstaande commando's, vervang `.venv/bin/python` door `.venv\Scripts\python` op Windows.

## Voer de tests uit

```bash
.venv/bin/python -m pytest
```

Verwacht: alle tests slagen. Nuttige varianten:

```bash
.venv/bin/python -m pytest -v                       # één regel per test
.venv/bin/python -m pytest tests/test_instruments.py # één bestand
.venv/bin/python -m pytest -k rate_limit             # tests die overeenkomen met een naam
```

## Voer de linter uit

```bash
.venv/bin/ruff check .
```

Verwacht: `All checks passed!`

## Start de app

```bash
.venv/bin/python -m aexapp
```

De app opent op de startpagina, met je markten, je shortlist en een knop "Indices" (met daarin de AEX en de DAX, en Europese, Amerikaanse en wereldindices, niet aangevinkt), en werkt op de achtergrond bij wat voor downloaden is aangevinkt (in het begin de AEX en DAX). Elke index die je daar kiest opent in een eigen venster, zodat je er meer naast elkaar kunt zetten. Met niets opgeslagen (een eerste start vanuit de broncode) legt een welkomstscherm uit wat er gebeurt en biedt het aan de hele historie te downloaden, met een voortgangsbalk en een Annuleer-knop; "Update now" gaat verder met een gestopte download. Dubbelklik op een rij, of selecteer hem en druk Enter, voor zijn kaart, die in een eigen venster opent met de indicatorbediening en de details van het aandeel als panelen ernaast. Je database, log en instellingen staan in de per-gebruiker datafolder (zie [trying-it-out.md](trying-it-out.md), check 7), nooit in de projectmap. Met "My indicators..." in een grafiek schrijf je eigen indicatoren, zie [indicator-reference.md](indicator-reference.md). `--software-rendering` is voor oude grafische drivers. Zie [trying-it-out.md](trying-it-out.md) voor waar je naar kunt kijken.

## Lees de API-documentatie

De code heeft docstrings, dus Python's ingebouwde viewer werkt:

```bash
.venv/bin/python -m pydoc aexapp.repository
.venv/bin/python -m pydoc aexapp.datasource.yahoo
.venv/bin/python -m pydoc -b      # alles in een webbrowser bladeren
```
