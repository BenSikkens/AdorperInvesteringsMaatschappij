# Uitproberen

Hands-on checks voor wat er tot nu toe is gebouwd. Voer alles uit vanuit de projectroot na [installeren](getting-started.md). Gebruik `.venv\Scripts\python` op Windows. Checks 1 tot 4, 8, 9 en 13 hebben internet nodig, en de demo's in checks 14, 16 en 17 ook (elk meldt het); de andere werken offline. De app zelf werkt zijn data op de achtergrond bij, maar werkt ook offline met wat is opgeslagen.

## 1. Voer de end-to-end demo uit

```bash
.venv/bin/python scripts/examples/demo.py
```

Hij slaat de 6373 meegeleverde instrumenten op, haalt twee weken prijzen op voor `^AEX`, `ASML.AS`, `SHELL.AS` en `REN.AS`, slaat ze op, en print de laatste 5 dagen van elk.

Je zou moeten zien: `Stored 6373 instruments`, een "days stored" regel per symbool (ongeveer 10 tot 11 dagen), en een tabel met prijzen. Hij gebruikt een tijdelijke database, dus er wordt niets bewaard.

Om de database te bewaren en zelf te inspecteren, geef een bestandsnaam mee:

```bash
.venv/bin/python scripts/examples/demo.py my-test.db
```

## 2. Haal prijzen op van Yahoo

```bash
.venv/bin/python - <<'PY'
from datetime import date, timedelta
from aexapp.datasource import YahooDataSource

source = YahooDataSource()
for row in source.fetch_daily("ASML.AS", date.today() - timedelta(days=7), date.today()):
    print(row.date, row.close, row.volume)
PY
```

Verwacht: één regel per handelsdag. Probeer `^AEX` (de index; volume is `0`) en `REN.AS`.

## 3. Controleer de getypeerde fouten

Onbekende ticker:

```bash
.venv/bin/python - <<'PY'
from datetime import date, timedelta
from aexapp.datasource import YahooDataSource, DataSourceError

try:
    YahooDataSource().fetch_daily("NOPE123.AS", date.today() - timedelta(days=7), date.today())
except DataSourceError as exc:
    print(type(exc).__name__, "-", exc)
PY
```

Verwacht: `EmptyResultError`.

Geen netwerk: verbreek de internetverbinding (of zet Wi-Fi uit), en voer check 2 opnieuw uit. Verwacht: `SourceUnavailableError`, nooit een ruwe library exception. Let op dat het script in check 2 het niet opvangt, dus je ziet de fout geprint als een traceback die eindigt in `SourceUnavailableError`.

## 4. Sla prijzen op en lees ze terug

```bash
.venv/bin/python - <<'PY'
from datetime import date, timedelta
from pathlib import Path
from aexapp.datasource import YahooDataSource
from aexapp.instruments import load_instruments
from aexapp.repository import PriceRepository

repo = PriceRepository.at_path(Path("try.db"))
repo.upsert_instruments(load_instruments())
rows = YahooDataSource().fetch_daily("ASML.AS", date.today() - timedelta(days=30), date.today())
repo.upsert_prices(rows)
print("stored:", len(repo.get_prices(["ASML.AS"])))
print("last date:", repo.get_last_date("ASML.AS"))

repo.upsert_prices(rows)   # dezelfde rijen opnieuw
print("after storing again:", len(repo.get_prices(["ASML.AS"])))   # ongewijzigd: geen duplicaten

start = date.today() - timedelta(days=7)
print("last week:", [r.date.isoformat() for r in repo.get_prices(["ASML.AS"], start=start)])
repo.close()
PY
```

Verwacht: de twee aantallen zijn gelijk, en de daterange query geeft alleen de laatste week terug. Voer het script een tweede keer uit: de getallen blijven hetzelfde, omdat `try.db` blijft bestaan. Verwijder `try.db` om opnieuw te beginnen.

## 5. Kijk in de database

De database is een normaal SQLite bestand. Alleen met Python:

```bash
.venv/bin/python - <<'PY'
import sqlite3
con = sqlite3.connect("try.db")
print(con.execute("select count(*) from instruments").fetchone())
print(con.execute("select count(*) from prices_daily").fetchone())
for row in con.execute(
    "select i.symbol, p.date, p.close from prices_daily p "
    "join instruments i on i.id = p.instrument_id order by p.date desc limit 3"
):
    print(row)
PY
```

( Dit is alleen een handmatige check; de app zelf schrijft nooit SQL buiten het repository package.) Als je het `sqlite3` commando of een tool zoals DB Browser for SQLite hebt, open `try.db` daar dan in plaats daarvan.

## 6. Wijzig de instrumentenlijst

De meegeleverde lijst is [src/aexapp/data/instruments.csv](../../src/aexapp/data/instruments.csv): `symbol,name,type,currency`, waar `type` `index` of `stock` is.

1. Kopieer hem naar `my-list.csv` en voeg een regel toe of verwijder er een.
2. Laad hem:

   ```bash
   .venv/bin/python -c "
   from pathlib import Path
   from aexapp.instruments import load_instruments
   print(len(load_instruments(Path('my-list.csv'))))"
   ```

3. Breek hem met opzet (bijvoorbeeld zet een `type` op `fund`, herhaal een symbool, of laat een naam leeg). Verwacht: `InstrumentFileError` met het regelnummer en de reden.

Let op: hoe de meegeleverde aandelenlijst tegen Euronext is gecontroleerd, en wat nog niet bevestigd is, staat in [data-verification.md](data-verification.md).

## 7. Waar de echte database heen gaat

Wanneer je `PriceRepository()` aanmaakt zonder pad, wordt het bestand aangemaakt in de per-gebruiker datafolder:

| Systeem | Locatie |
|---|---|
| Windows | `%APPDATA%\AexApp\prices.db` |
| macOS | `~/Library/Application Support/AexApp/prices.db` |
| Linux | `$XDG_DATA_HOME/AexApp/prices.db`, meestal `~/.local/share/AexApp/prices.db` |

```bash
.venv/bin/python -c "from aexapp.repository import default_db_path; print(default_db_path())"
```

Dit print alleen het pad. De voorbeelden hierboven vermijden schrijven daar.

## 8. Laad de volledige historie

Download alles wat beschikbaar is voor elk instrument (ongeveer 140.000 rijen, ongeveer 15 seconden):

```bash
.venv/bin/python -m aexapp.history --db full.db
```

Verwacht: een regel per instrument, zoals `[1/72] ^AEX ... 8727 days`, en een laatste `Loaded 72 of 72 instruments, ... daily rows.` Fouten worden aan het eind lijsted en de exit code is 1; één falend instrument stopt de anderen niet. Voer het een tweede keer uit: het rijaantal blijft hetzelfde, omdat rijen worden upserted.

Dezelfde load, met een opzettelijk ongeldige ticker om faalsoordeel te tonen, staat in [scripts/examples/history_demo.py](../../scripts/examples/history_demo.py).

Opties: `--db FILE` (standaard is de per-gebruiker datafolder in check 7) en `--instruments FILE` (een CSV zoals in check 6). Probeer een kleine CSV met één slechte ticker zoals `BAD.AS` om een fout gerapporteerd te zien.

## 9. Update alleen wat missing is

Dit is wat de app bij start doet. Voer de demo uit die een app imiteert die een maand geleden voor het laatst is gebruikt:

```bash
.venv/bin/python scripts/examples/update_demo.py
```

Verwacht, in drie stappen:

1. Een initiële load tot 30 dagen geleden (duizenden rijen per instrument).
2. De update haalt ongeveer 22 dagen per instrument op, waarvan ongeveer 21 nieuw zijn. De eerste dag die hij vraagt is een week vóór de laatst opgeslagen dag: de laatst opgeslagen dag wordt ververst voor het geval hij is opgeslagen voordat de beurs sloot, en de week ervoor wordt vergeleken met wat er is opgeslagen om gecorrigeerde historie te notice.
3. Een tweede update haalt ongeveer 6 dagen per instrument op en rapporteert `0 new`, dus opnieuw uitvoeren verandert niets.

Op je eigen database uit check 8:

```bash
.venv/bin/python -m aexapp.history --db full.db --update
```

Een instrument zonder opgeslagen data krijgt zijn volledige historie. Een weekend of feestdag zonder nieuwe prijzen is geen fout.

### Het voortgangsvenster

```bash
.venv/bin/python scripts/examples/update_dialog_demo.py
```

Een voortgangsbalk venster verschijnt en vult per instrument terwijl een achtergrondthread downloadt. Het script print hoeveel 100 ms clock ticks de UI thread tijdens de update heeft afgehandeld; een hoog getal toont dat het venster responsief bleef. Zonder een display, voer het uit met `QT_QPA_PLATFORM=offscreen`: het venster is onzichtbaar maar de output is hetzelfde.

## 10. Start zonder internet

Voer de offline demo uit:

```bash
.venv/bin/python scripts/examples/offline_demo.py
```

1. Een online update slaagt en legt de tijd van de laatste succesvolle update vast.
2. Een start zonder internet (gesimuleerd) leest nog steeds de opgeslagen data. Het bericht is `Data source unavailable (no connection or the service is down). Showing stored data up to ... Last successful update: ...`. Na drie mislukte instrumenten op een rij worden de rest overgeslagen, dus een offline start wacht niet op een timeout op elk instrument.
3. Een eerste start offline met niets opgeslagen zegt `No prices are stored yet; connect to the internet to download them.`

Om het voor echt te proberen, voer `python -m aexapp.history --db full.db --update` uit uit check 8 met Wi-Fi uitgeschakeld: hij print een fout per instrument, dan de samenvatting. De opgeslagen prijzen in `full.db` worden niet aangeraakt.

Andere berichten die je kunt zien: `too many requests; try again in a few minutes` wanneer Yahoo rate limiteert, `N of M instruments could not be updated (...)` wanneer alleen sommige falen, en `The update failed unexpectedly (...) Details are in the log.` voor elke andere fout. Het unexpected-error geval wordt gelogd met de `aexapp.refresh` logger.

## 11. Lees de log

Elke command line run en elke app run schrijft een logfile:

| Systeem | Locatie |
|---|---|
| Windows | `%APPDATA%\AexApp\aexapp.log` |
| macOS | `~/Library/Application Support/AexApp/aexapp.log` |
| Linux | `$XDG_DATA_HOME/AexApp/aexapp.log`, meestal `~/.local/share/AexApp/aexapp.log` |

Het bestand roteert op 1 MB en bewaart 3 oudere bestanden (`aexapp.log.1`, ...). Elke regel heeft de tijd, het niveau, het deel van de app en het bericht.

Zie dezelfde fout zoals de gebruiker hem ziet en zoals de log hem vastlegt:

```bash
.venv/bin/python scripts/examples/logging_demo.py          # INFO
.venv/bin/python scripts/examples/logging_demo.py DEBUG    # meer detail
.venv/bin/python scripts/examples/logging_demo.py ERROR    # bijna niets
```

Kies het niveau voor een echte run met `--log-level` of de `AEXAPP_LOG_LEVEL` omgevingsvariabele (`DEBUG`, `INFO`, `WARNING`, `ERROR`; standaard `INFO`):

```bash
.venv/bin/python -m aexapp.history --update --log-level DEBUG
AEXAPP_LOG_LEVEL=DEBUG .venv/bin/python -m aexapp.history --update
```

Het commando print het logfile pad aan het eind. Wat er wordt gelogd: elk mislukt Yahoo verzoek (symbool, daterange, de oorspronkelijke library fout), elk mislukt of overgeslagen instrument, repository fouten met de volledige traceback, onverwachte crashes van de achtergrond update, en niet-opgevangen exceptions. Wat de gebruiker ziet bevat nooit deze details, alleen berichten zoals `Data source unavailable (...)` of `Details are in the log file.`

## 12. Settings

Voer de settings demo uit:

```bash
.venv/bin/python scripts/examples/settings_demo.py
```

Hij slaat een watchlist op, "herstart" en leest het terug, beschadigt het bestand met opzet (de app start met defaults en bewaart het beschadigde bestand als `settings.json.corrupt`), en toont dat een onmogelijk save `False` teruggeeft in plaats van te crashen. De log regels voor de laatste twee stappen worden aan het eind geprint.

Met de hand, het echte bestand is `settings.json` in dezelfde per-gebruiker datafolder als de database (zie check 7). Het is gewone JSON die je in elke editor kunt openen:

```bash
.venv/bin/python - <<'PY'
from aexapp.settings import Settings

settings = Settings()                       # het echte bestand
print("saved watchlist:", settings.watchlist)  # None tot een keuze wordt gemaakt
settings.set_watchlist(["^AEX", "ASML.AS"])
print("after save:", Settings().watchlist)     # opnieuw lezen van schijf
settings.reset("watchlist")                    # terug naar de default
PY
```

Probeer het bestand te bewerken naar iets ongeldigs (bijvoorbeeld een sluitende accolade verwijderen) en voer het script opnieuw uit: het print `None`, en `settings.json.corrupt` verschijnt naast het origineel.

## 13. Verifieer tickers en prijzen

```bash
.venv/bin/python -m aexapp.checks coverage
.venv/bin/python scripts/examples/compare_demo.py
```

De eerste listeert elk instrument met zijn aantal rijen en eerste en laatste dag, gevolgd door `Missing or wrong tickers:` (verwacht: `none`), verouderde instrumenten en dagen zonder prijs. Het duurt ongeveer 10 seconden. De tweede toont de vergelijkingsoutput met stand-in waarden: vier `ok` en één `DIFFERENT`. Voor de echte spot-check tegen live.euronext.com, volg [data-verification.md](data-verification.md).

## 14. Het watchlist venster

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/watchlist_demo.py watchlist.png
```

De eerste opent de app op de startpagina (check 56); druk op "Indices" en "AEX" en een venster met de tabel verschijnt direct met wat er ook is opgeslagen (leeg bij een eerste run: zie check 31), een voortgangsbalk voert de update uit, en daarna toont de tabel ▲ / ▼ veranderingen, met "Data as of <date>" eronder. Klik een kolomkop om te sorteren; lege cellen blijven onderaan. Zet het netwerk uit en start opnieuw: de opgeslagen rijen blijven zichtbaar en een banner zegt "Data source unavailable". Elke rij heeft een kleine trendlijn van de laatste drie maanden; hover erover om de verandering in woorden te lezen, en klik de "Trend" kop om daarop te sorteren. Het tweede commando print de tabel (met een 3-maanden trend kolom) en bewaart een afbeelding van het venster zonder een display nodig te hebben. De eerste start downloadt de volledige historie van alle instrumenten (ongeveer 15 seconden).

## 14b. Weekenden, feestdagen en correcties

```bash
.venv/bin/python scripts/examples/restatement_demo.py
```

Werkt offline. Na de eerste load toont het een update op een zondag (`ok`, 0 nieuwe rijen, de laatst opgeslagen dag blijft vrijdag), een update na een 2-voor-1 split (`history reloaded: True`, een tweede verzoek vanaf 1980, en de close van 2026-12-01 die verandert van 100.0 naar 50.0) en dezelfde update opnieuw (`history reloaded: False`).

## 15. Bouw de verpakte app

```bash
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python scripts/build.py
```

Het duurt ongeveer een minuut en eindigt met `Built .../dist/AI-mij/AI-mij (... MB ...)` en `Self-check of the built program: exit code 0`. Start het gebouwde programma zelf met `dist/AI-mij/AI-mij` (op Windows `dist\AI-mij\AI-mij.exe`): hetzelfde venster als `python -m aexapp` opent, zonder Python geïnstalleerd. `AI-mij --self-check` eindigt met 0 en toont niets. Op GitHub, voer de "build" workflow uit en download het `AI-mij-windows` artifact. Zie check 29 om het resultaat in een installer te verpakken en check 30 om er historie in mee te leveren. Zie [building.md](building.md).

## 16. De candlestick kaart

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/chart_demo.py chart.png
```

In de app, dubbelklik een rij: een kaartvenster opent met het laatste jaar candles en een volume-paneel, en de regel erboven toont datum, O/H/L/C, verandering en volume. Beweeg de muis over de kaart: een gestreepte lijn volgt hem en de regel erboven toont die dag. Scroll om in tijd te zoomen, sleep om te pannen; zoom uit om de volledige historie terug naar de notering te zien. Holle candles zijn stijgende dagen, gevulde candles dalende dagen. De index heeft geen volume, dus zijn volume-paneel blijft leeg. Klik 1M, 3M, 6M, 1Y, 5Y of Max boven de kaart om naar die periode te springen; de gekozen knop blijft ingedrukt tot je met de hand zoomt of pannt. Meerdere kaarten kunnen tegelijk open staan. De demo downloadt ASML, print de draw tijd van de volledige historie, de hover-tekst van de eerste en laatste dag en de periode die elke bereikknop toont, en bewaart een afbeelding. De indicator-vinkjes onder de regel boven de kaart komen aan bod in checks 24 tot 28.

## 17. Aandelen vergelijken

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/compare_chart_demo.py compare.png
```

In de app, Ctrl-klik (of Shift-klik) twee of drie rijen, en druk dan "Compare selected" (hij blijft uitgeschakeld tot een aandeel anders dan de index is geselecteerd). Eén venster opent met de index van je aandelen (dikke donkere streepjeslijn; in deze check de AEX) en je aandelen, allemaal startend op 100 op dezelfde dag; de legenda en de ticker aan het eind van elke lijn zeggen welke welke is, en de regel boven de kaart toont de waarde van elke lijn voor de dag onder de muis. Klik 1M ... Max: de lijnen starten opnieuw op 100 aan het begin van die periode. Vóór deze check is de tabel ongesorteerd (AEX eerst, dan op naam) tot je een kop klikt. De demo print, per bereik, de gemeenschappelijke startdag en de eindwaarde van elke lijn, en bewaart een afbeelding.

## 18. Kies wat je followed

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/watchlist_choice_demo.py
```

In de app druk "Edit shortlist...", vink een paar instrumenten uit (of "Select none" en vink de gewenste aan) en druk OK: de tabel toont alleen die. De knop staat boven "My shortlist" op de startpagina; zolang de shortlist leeg is heet hij "Choose stocks...". Sluit en start de app opnieuw: dezelfde instrumenten staan er. Om opnieuw te beginnen, verwijder `settings.json` in de datafolder (zie check 7 voor waar hij staat). De demo werkt offline: hij toont aanvankelijk niets opgeslagen, drie instrumenten aangevinkt en opgeslagen, dezelfde drie hersteld door een verse `Settings`, en wat een beschadigd settings bestand doet (alles wordt opnieuw getoond en het bestand wordt bewaard als `settings.json.corrupt`).

## 19. Software rendering

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/rendering_demo.py
```

In de app, vink "Software rendering (for old graphics drivers)" onder "Settings" op de startpagina aan: "Restart the app for this to take effect." verschijnt. Sluit en start opnieuw: het vakje staat nog steeds aangevinkt, en het logfile (check 7 voor de folder) bevat "Software rendering is on". Vink het uit om terug te gaan. `python -m aexapp --software-rendering` zet het aan voor één run zonder op te slaan. De demo werkt offline: hij slaat de setting op en herstelt hem, en dan tekent hij een kaart in elke modus in zijn eigen process en print de pyqtgraph options waarmee elk eindigde (`antialias=True` voor normaal, `antialias=False` en `Qt software OpenGL=True` voor software) en schrijft `rendering-normal.png` en `rendering-software.png` in de huidige folder. Of het een slechte driver oplost kan alleen op die PC worden beoordeeld.

## 20. Berichten in gewone taal

```bash
.venv/bin/python scripts/examples/errors_demo.py
```

Werkt offline. Hij triggert een niet-opgevangen fout en een startfout en print het berichtvenster dat de gebruiker zou zien (één zin plus het logfile pad), en dan de eerste regels van de log met de volledige stack trace. Met de hand: start de app met het netwerk uit voor de "Data source unavailable" banner (geen technische woorden), of maak de database onleesbaar (bijvoorbeeld `chmod 000` op `prices.db` in de datafolder, check 7) en start de app: een berichtvenster zegt dat de app niet kon starten en noemt het logfile, en de log heeft de details. Herstel de permissions daarna.

## 21. Datanauwkeurigheidscontrole

```bash
.venv/bin/python scripts/examples/accuracy_demo.py
.venv/bin/python -m aexapp.checks latest --days 3 --symbols ^AEX ASML.AS
```

De demo werkt offline op stand-in closes: hij print de `latest` tabel, en dan een `compare --stored` run waarin twee waarden matchen en één met opzet fout is (`DIFFERENT`, exit code 1). Het tweede commando toont je eigen opgeslagen closes (start de app eerst zodat er enkele zijn); `no data` betekent dat er niets is opgeslagen voor dat instrument. Voor de echte check tegen Euronext, volg de checklist in [data-verification.md](data-verification.md).

## 22. Gekoppelde tijdassen

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/linked_charts_demo.py
```

In de app dubbelklik twee verschillende aandelen om twee kaarten te openen en ze naast elkaar te zetten. Zoom of sleep er één met de muis: de andere volgt (de prijs-as blijft zijn eigen). Vink "Link time axes of open charts" onder "Settings" uit en verplaats één kaart: de andere blijft staan. Vink het opnieuw aan: beide springen naar de range van de kaart die je als laatste bewoog. Een vergelijkingskaart ("Compare selected") linkt op dezelfde manier. De demo heeft geen netwerk of display nodig: hij print de tijdrange van twee kaarten met linking aan, uit en opnieuw aan, en bewaart een afbeelding van elk venster.

## 23. Technische indicators

```bash
.venv/bin/python scripts/examples/indicators_demo.py
.venv/bin/python scripts/examples/indicators_demo.py ASML.AS
```

De eerste gebruikt verzonnen closes; de tweede leest de opgeslagen closes van ASML uit de database van de app (start de app eerst). Beide printen de laatste zes dagen met de close, SMA(20), EMA(50), RSI(14), de drie Bollinger lijnen en MACD met zijn signaal en histogram, en tonen dan dat te korte input `None` waarden geeft in plaats van een fout. Sanity checks: RSI is altijd tussen 0 en 100, de Bollinger midden is gelijk aan de SMA(20), en het histogram is gelijk aan MACD minus signaal. Er wordt nog niets getekend.

## 24. Moving averages op de kaart

```bash
.venv/bin/python -m aexapp
.venv/bin/python scripts/examples/overlays_demo.py ASML.AS overlays.png
```

In de app dubbelklik een aandeel om zijn kaart te openen. Vink "SMA 20" aan: een doorblauwe lijn verschijnt en een legenda noemt hem; vink "EMA 50" aan voor een gestreepte oranje. Hover over de kaart: de bovenste regel voegt `SMA 20 ...` en `EMA 50 ...` waarden toe (een streepje vóór de eerste dag die er een heeft). Druk 1M, 6M, Max of zoom met de muis: de lijnen blijven en zijn juist aan de linkerrand. Druk op de instellingenknop naast SMA om een periode te wijzigen (kies 10, 20, 50, 100 of 200, of typ je eigen zoals 30): de selectievakje tekst en legenda veranderen. Cancel verandert niets. Sluit de kaart en open een andere: de keuze is terug (check 28). De demo werkt zonder een display: hij vinkt beide averages aan, print de legenda en hover regel, en schrijft `overlays.png` van ASML's opgeslagen prijzen (of verzonnen prijzen wanneer je geen symbool geeft).

## 25. RSI-paneel

```
.venv/bin/python scripts/examples/rsi_demo.py ASML.AS rsi.png
```

In de app dubbelklik een aandeel, vink "RSI 14" aan: een paneel verschijnt onder het volume met een paarse lijn tussen 0 en 100 en gestreepte geleiders op 30 (oversold) en 70 (overbought). Hover: de bovenste regel eindigt met `RSI 14 ...`. Druk 1M of zoom met de muis: het RSI-paneel zoemt mee met de prijskaart (en met andere open kaarten wanneer "Link time axes" aan staat). Wijzig het getal naast het selectievakje (2 tot 100): de selectievakje tekst en de lijn veranderen. Vink het uit: het paneel gaat weg en de datums bewegen terug onder het volume. Sluit de kaart en open een andere: de keuze is terug (check 28). De demo werkt zonder een display en schrijft `rsi.png`.

## 26. Bollinger Bands

```
.venv/bin/python scripts/examples/bollinger_demo.py ASML.AS bollinger.png
```

In de app dubbelklik een aandeel, vink "Bollinger 20, 2" aan: drie blauwgroene lijnen verschijnen over de candles (gestippeld boven en onder, doorgetrokken midden) met een licht gearceerd gebied ertussen, en de legenda noemt ze. Hover: de bovenste regel voegt `BB upper / middle / lower` toe. Druk 1M, Max of zoom: de bands blijven en het gearceerde gebied dekt de hele historie. Druk op de instellingenknop van Bollinger om de periode te wijzigen (10, 20, 50, ... of typ je eigen) en de standaardafwijkingen (0.5 tot 5): de selectievakje tekst en legenda veranderen. Cancel verandert niets. Met het RSI-paneel uit vullen de plots het venster zonder lege strip onderaan. Sluit de kaart en open een andere: de keuze is terug (check 28). De demo schrijft `bollinger.png`.

## 27. MACD-paneel

```
.venv/bin/python scripts/examples/macd_demo.py ASML.AS macd.png
```

In de app dubbelklik een aandeel. Alle indicatoren staan in de lijst naast de grafiek (check 35). Vink "MACD 12/26/9" aan: een paneel verschijnt onderaan met een histogram (groen boven nul, rood eronder), een doorblauwe MACD lijn, een gestreepte oranje signaallijn en een legenda; de datums bewegen eronder. Hover: de bovenste regel eindigt met `MACD ... Signal ... Hist ...`. Zoom of druk 1M: alle panelen bewegen samen. Vink RSI ook aan: de datums blijven onder het MACD-paneel; vink MACD uit en ze bewegen naar het RSI-paneel. Druk op de instellingenknop naast MACD om de perioden te wijzigen (een snelle waarde boven de langzame wordt omgewisseld). Het venster blijft smal zelfs met elke indicator aan. Sluit de kaart en open een andere: de keuze is terug (check 28). De demo schrijft `macd.png`.

## 28. Opgeslagen indicatorkeuzes

```
.venv/bin/python scripts/examples/indicator_settings_demo.py
```

De demo gebruikt een tijdelijk settings bestand (nooit het jouwe) en verzonnen prijzen. Hij zet indicators aan, print de opgeslagen JSON (`overlays` en `panels`), opent een tweede kaart die met dezelfde keuze komt, toont dat een hand-geëditte slechte waarde terugvalt op zijn default, dat een beschadigd bestand de defaults geeft en bewaard wordt als `settings.json.corrupt`, en dat een bestand dat niet kan worden geschreven een simpel bericht geeft terwijl de kaart doorwerkt.

In de app: open een kaart, vink "SMA 20" aan, vink "RSI 14" aan, zet de RSI periode op 9, druk op de instellingenknop van Bollinger en vink de bands aan, sluit de kaart en open een andere (of herstart de app): dezelfde indicators staan aan met dezelfde perioden. Open `settings.json` in de datafolder (zie check 7): onder `indicators` zie je `overlays`, `panels` en `unused`. Om het faalbericht te zien, maak `settings.json` read-only (of zijn folder), wijzig een indicator en lees de rode regel onder de besturing; de kaart werkt nog steeds.

## 29. Installatieprogramma

```
.venv/bin/python scripts/examples/installer_plan.py
```

Op elk systeem print dit wat het installatieprogramma is ingesteld om te doen. De echte checks hebben Windows nodig:

1. Op GitHub open de latest run van de `build` workflow: de stappen "Build the installer" en "Try the installer (install, upgrade, uninstall)" moeten groen zijn, en het artifact `AI-mij-Setup` bevat `AI-mij-Setup-<versie>.exe`.
2. Op de doel-PC (of elke Windows 10 PC) voer die setup uit. Er mag geen administrator prompt verschijnen. Nadat hij klaar is is er een `AI-mij` entry in het Start menu en start de app.
3. Start de app één keer (hij slaat data op in `%APPDATA%\AexApp`), sluit hem, voer dezelfde setup opnieuw uit: hij upgradet ter plaatse en je opgeslagen prijzen en watchlist staan er nog.
4. Uninstall vanuit Settings, Apps. Aan het eind vraagt een vraag of je je opgeslagen prijzen wilt verwijderen; antwoord No en controleer dat `%APPDATA%\AexApp` nog bestaat; installeer opnieuw en de historie is er. Uninstall nog één keer en antwoord Ja om te zien dat de folder wordt verwijderd.

Meld alles wat anders is; het installatieprogramma is nog niet op Windows uitgevoerd. De stap-voor-stap handleiding voor een PC waar je alleen de GitHub-repository van hebt is de [Installatiehandleiding](installation-how-to.md).

## 30. Prefilled database

```
.venv/bin/python scripts/examples/seed_demo.py
```

Offline, alleen tijdelijke folders: hij toont een eerste start (geen database: de seed wordt erin gekopieerd en de historie is er), een tweede start of herinstall (de database bestaat, de seed wordt niet gebruikt en een dag die intussen is toegevoegd wordt bewaard) en een beschadigde seed (genegeerd, geen database achtergelaten). Met een echte seed print hij de echte getallen:

```
.venv/bin/python -m aexapp.seed build --out /tmp/seed/prices.db      # heeft netwerk nodig, ongeveer 20 seconden
.venv/bin/python scripts/examples/seed_demo.py /tmp/seed/prices.db
```

Op de doel-PC (met een installer gebouwd na `python -m aexapp.seed build`): installeer met geen `%APPDATA%\AexApp` folder, start de app: de watchlist en kaarten tonen direct data, dan voegt de update balk de nieuwste dagen toe. Uninstall met behoud van je data, installeer opnieuw: er wordt niets vervangen.

## 31. Eerste start

```
.venv/bin/python scripts/examples/first_run_demo.py welcome.png
```

Offline, verzonnen prijzen, een tijdelijke database. Hij start het hoofdvenster zoals de app bij een eerste start doet en speelt drie bezoeken af: het welkomstscherm (bewaard als `welcome.png`) beantwoord met "Not now", dus er wordt niets gedownload en het venster zegt `Press "Update now" to download the history`; "Update now" met een stop na twee instrumenten, die de twee bewaart en `Download stopped after 2 instruments ...` toont; en nog eens "Update now", die de andere twee laadt. Hij eindigt met `Result: all instruments loaded`.

Echt: start de app op een lege datafolder (hij gebruikt de per-gebruiker datafolder; om te proberen zonder de jouwe aan te raken, zet je `XDG_DATA_HOME` op een lege folder op Linux, of `APPDATA` op Windows):

```
XDG_DATA_HOME=/tmp/empty-aex .venv/bin/python -m aexapp
```

1. Een welkomstscherm legt de app uit. Druk op "Not now": de tabel toont de instrumenten zonder prijzen en de regel eronder zegt dat je op "Update now" moet drukken.
2. Druk op "Update now": een venster toont "Downloading <symbol> (k of n)" en een balk die per instrument vult.
3. Druk halverwege op Annuleer. Na de instrumenten die bezig zijn komt het venster terug, met een gele banner `Download stopped after n instruments ...` en de geladen rijen ingevuld.
4. Druk nog eens op "Update now" (of sluit en start de app): alleen de ontbrekende instrumenten worden opgehaald, de banner verdwijnt en elke rij heeft prijzen.

## 32. Waarschuwing voor verouderde data

```
.venv/bin/python scripts/examples/staleness_demo.py stale.png
```

Offline, verzonnen data, een tijdelijk instellingenbestand. Hij doet alsof het maandag 28 december 2026 is en toont de banner in vier gevallen: een nieuwste prijs van vrijdag (geen banner: een weekend is niet verouderd); een nieuwste prijs van 18 december na een geslaagde update (`Prices may be out of date: the newest stored price is from 2026-12-18 (10 days ago). Check your internet connection, then press "Update now".`, afbeelding in `stale.png`); hetzelfde na een mislukte update (die houdt `Data source unavailable ...`); en de drempel verhoogd naar 14 dagen in het instellingenbestand (geen banner).

Echt: stop de app, zet `"stale_after_days": 0` in `settings.json` (het bestand uit check 12) en start hem met het netwerk uit. De banner waarschuwt nu voor alles wat ouder is dan vandaag. Haal de regel weg om terug te gaan naar 3 dagen.

## 33. CSV-export

```
.venv/bin/python scripts/examples/export_demo.py export.csv
```

Offline, verzonnen prijzen, een tijdelijke database. Hij exporteert één instrument en daarna alle (bewaard als `export.csv`), print de eerste regels zoals geschreven (`ASML.AS;2026-12-21;200;202,5;198,5;200,35;200,35;1000000`), leest het bestand terug met een puntkomma en decimale komma om te laten zien dat er niets verloren gaat, en toont dat een ontbrekende map een fout geeft en een onbekend instrument geen bestand.

In de app: druk op "Export CSV..." onder de tabel.

1. Kies "All instruments" en "Choose file...". Accepteer de voorgestelde naam, `aex-prices-<datum>.csv` in je thuismap. Onder de tabel zegt de app `Exported <n> rows to <path>`.
2. Open het bestand in Excel of LibreOffice (dubbelklikken is genoeg): één kolom per veld, prijzen als getallen met een decimale komma, datums als `2026-12-21`.
3. Selecteer twee rijen in de tabel (Ctrl-klik) en exporteer opnieuw: nu is "Only the selected rows (2)" beschikbaar, en het bestand bevat alleen die.
4. Kies een map waarin je niet kunt schrijven: de regel onder de tabel zegt dat het bestand niet geschreven kon worden en dat je een andere map moet kiezen. Zet gerust eerst het netwerk uit: de export werkt nog steeds.

## 34. 52-wekenbereik

```
.venv/bin/python scripts/examples/price_context_demo.py context.png
```

Offline, verzonnen prijzen, een tijdelijke database. Hij toont vijf aandelen in de watchlist met hun `52w high`, `52w low` en `Drawdown`: één op zijn hoogtepunt (`0.00%`), één ver eronder (`-51.49%`), één waarvan de 300-piek meer dan een jaar oud is (die telt niet meer mee), een nieuw genoteerd aandeel met een paar dagen, en één met een enkele dag (streepjes, er is nog geen bereik). Hij controleert de formule met de hand voor één rij, slaat een nieuwe dag op en laat de drawdown veranderen (`-51.49%` naar `-18.27%`). De afbeelding is `context.png`.

In de app (`python -m aexapp`), met de echte data:

1. De tabel heeft de kolommen "52w high", "52w low" en "Drawdown" na "Trend". De drawdown van de AEX of van een aandeel dat op zijn hoogtepunt sloot is `0.00%`.
2. Hover over de kop "Drawdown": die zegt dat het de afstand onder het 52-wekenhoogtepunt is, en dat 0.00% een slot op het hoogtepunt betekent. Hover over een drawdown-cel: die noemt de hoogste en de laagste koers.
3. Klik de kop "Drawdown": de aandelen het dichtst bij hun jaarhoogtepunt komen eerst, een tweede klik zet de aandelen het verst eronder eerst. Instrumenten met te weinig data blijven onderaan.
4. Zet het netwerk uit en start opnieuw: de waarden zijn er nog, ze komen uit opgeslagen prijzen.

Het bereik gebruikt slotkoersen, dus het kan een beetje afwijken van een site die intradag hoogste en laagste koersen toont.

## 35. De lijst met indicatoren

De indicatoren van een grafiek staan in één lijst, onder koppen.

```
.venv/bin/python scripts/examples/indicator_panel_demo.py pictures
```

Offline, verzonnen koersen. Hij toont de lijst zoals je hem van boven naar beneden leest, wijzigt de RSI-periode en haalt de Parabolic SAR uit gebruik. `pictures/panel.png` toont de grafiek met zijn lijst (maak eerst de map aan, of laat het argument weg).

In de app, dubbelklik een aandeel:

1. Het paneel "Indicators" heeft de koppen "On the price chart" en "Below the chart", en "My own indicators" zodra je er een geschreven hebt. Er is geen knop "Advanced".
2. Elke indicator is één regel: een vinkje en de naam met de perioden. "Volume average 20" heeft geen vinkje.
3. Druk op de instellingenknop rechts van "RSI 14" en kies 9: de regel zegt "RSI 9" en het paneel volgt meteen. Regels zonder iets om in te stellen hebben geen knop.
4. De gids, de toetsen, "Indicator settings..." en "My indicators..." staan onderaan. Tab gaat in leesvolgorde door de regels.
5. Maak het venster laag: de lijst schuift, en geen naam wordt afgesneden.

## 36. Uitleg bij de indicators

```
.venv/bin/python scripts/examples/indicator_help_demo.py pictures
```

Offline, verzonnen prijzen. Hij print de tooltip van elke indicatorbesturing, toont dat Tab naar "RSI 14" zijn tip toont terwijl een muisklik geen tweede toevoegt, bevestigt dat de toegankelijke beschrijving dezelfde tekst is, en opent de gids (`pictures/guide.png`, en de kaart in `pictures/chart.png`; maak de folder eerst aan, of laat het argument weg). Hij eindigt met `Result: ok`.

In de app, dubbelklik een aandeel:

1. Laat de muis rusten op "SMA 20": een tooltip zegt dat het de gemiddelde slotkoers van de laatste dagen is en waar dat voor dient. Doe hetzelfde met "EMA 50". Doe het met "Bollinger 20, 2", "RSI 14" en "MACD 12/26/9". De RSI-tip vertelt wat boven 70 en onder 30 betekent.
2. Druk op Tab om zonder muis door de besturing te gaan: elke indicatorbesturing toont zijn tooltip zodra hij focus krijgt, en hij verdwijnt als je verder gaat.
3. Druk "Indicator guide...": een venster legt elke indicator uit onder "What it shows", "How to read it" en "Keep in mind", en noemt dan wat woorden als "overbought" en "trend" betekenen. Scrol met de pijltjestoetsen of Page Down, en sluit met Escape.
4. Lees de teksten als iemand die nooit een indicator heeft gebruikt: is er een woord dat je niet kent en dat niet in de lijst aan het eind staat?

## 37. Relatieve sterkte t.o.v. de AEX

```
.venv/bin/python scripts/examples/relative_strength_demo.py pictures/rs
```

Offline, verzonnen prijzen, een tijdelijke database. Hij print de kolommen "vs AEX 1M/3M/1Y" voor een aandeel dat de index verslaat (Leader, `▲ +8.80%` over 1M), een aandeel dat steeg maar achterblijft (Laggard, `▼ -0.20%`), de AEX zelf en een aandeel met tien dagen historie (streepjes). Hij controleert Leaders 1M-cijfer met de hand, print een tooltip en opent de vergelijkingskaart met het relatieve-sterktepaneel aan, en print waar elke lijn begint (100) en eindigt. `pictures/rs-table.png` en `pictures/rs-chart.png` tonen beide (maak de map eerst aan, of laat het argument weg).

In de app (`python -m aexapp`), met de echte data:

1. De tabel heeft "vs AEX 1M", "vs AEX 3M" en "vs AEX 1Y" vóór "Date". De AEX-rij toont streepjes. Een aandeel dat de index verslaat toont `▲` en een plusteken, een aandeel dat achterblijft toont `▼`, ook als het aandeel zelf steeg.
2. Hover over een cel: een zin geeft beide rendementen en zegt hoeveel procent beter of slechter dan de AEX het aandeel deed. Hover over een kop: die zegt wat de kolom betekent.
3. Klik een kop: één klik zet de beste presteerders eerst, de volgende de slechtste eerst, en lege cellen blijven laatst.
4. Selecteer twee of drie aandelen, druk "Compare selected" en vink "Relative strength vs AEX" aan: onder de kaart verschijnt een tweede paneel met één lijn per aandeel, allemaal startend op 100. Een stijgende lijn is een aandeel dat het beter doet dan de AEX; onder 100 doet het het slechter. Beweeg de muis over de kaart: de regel erboven voegt "| vs AEX:" toe met de waarden van die dag. Zoom of sleep één paneel: het andere volgt. Vink het vakje uit en het paneel verdwijnt.
5. Klik 1M ... Max met het paneel aan: de lijnen starten opnieuw op 100. Het eind van elke lijn komt overeen met het cijfer in de tabel voor dezelfde periode.
6. Zet het netwerk uit en start opnieuw: alles is er nog.

## 38. Volume-gemiddelde en pieken

```
.venv/bin/python scripts/examples/volume_demo.py volume.png
```

Offline, verzonnen prijzen. Een aandeel verhandelt ongeveer 1.000 aandelen per dag met één piek (4.500), één drukke dag onder tweemaal het gemiddelde en één rustige dag. Hij print de hovertekst van die dagen (`Vol 4,500 (3.8x avg, SPIKE)`), controleert het 20-daagse gemiddelde met de hand (`1180.0`), zet de periode op 5 dagen en laat het gemiddelde meebewegen, en laat zien dat een index zonder volume geen gemiddelde heeft. De afbeelding is `volume.png`.

In de app, dubbelklik een aandeel:

1. Het volumepaneel heeft een zwarte lijn, "Volume avg 20", over de balken. Boven de kaart toont het vak "Volume average" 20.
2. Balken van dagen met meer dan tweemaal het gemiddelde zijn oranje. Beweeg de muis erover: de regel boven de kaart zegt `Vol 4,500 (3.8x avg, SPIKE)`. Op een gewone dag staat bijvoorbeeld `(1.0x avg)` zonder het woord.
3. Zet het vak op 5: de lijn volgt het volume nauwer en de pieken veranderen. Sluit de kaart en open een andere: het vak zegt nog steeds 5.
4. Laat de muis op het vak rusten: een tooltip legt het gemiddelde en de pieken in gewone woorden uit. De "Indicator guide..." heeft een onderdeel "Volume average".
5. Open de AEX: die heeft geen volume, dus er is geen lijn en het vak is grijs.

## 39. Golden Cross en Death Cross

```
.venv/bin/python scripts/examples/crossover_demo.py pictures/cross
```

Offline, verzonnen prijzen. Een prijskromme daalt, stijgt en daalt weer, dus het 50-daagse gemiddelde kruist het 200-daagse omhoog en later omlaag. Hij print de datums van beide kruisingen, dan de watchlistkolom "Signal" voor vier aandelen (een Golden Cross drie handelsdagen geleden, een Death Cross gisteren, een oude die niet meer getoond wordt, en een aandeel met te weinig historie) met het begin van elke tooltip, en de hovertekst op de kruisingsdagen (`Golden Cross`, `Death Cross`). `pictures/cross-table.png` en `pictures/cross-chart.png` tonen beide (maak de map eerst aan, of laat het argument weg).

In de app (`python -m aexapp`), met de echte data:

1. De tabel heeft een kolom "Signal" vóór "Date". Een aandeel waarbij het 50-daagse gemiddelde het 200-daagse in de laatste 10 handelsdagen kruiste toont `▲ Golden Cross` of `▼ Death Cross`; de meeste rijen zijn leeg, want kruisingen zijn zeldzaam. Hover over de kop: die zegt wat de kolom betekent.
2. Hover over een gevulde cel: de tooltip noemt de dag en hoeveel handelsdagen geleden het was, en zegt dat het de toekomst niet voorspelt. Klik de kop om die rijen bovenaan te zetten.
3. Dubbelklik een aandeel, vink "Golden/Death Cross" aan: een groene `▲ Golden Cross` of een oranje `▼ Death Cross` verschijnt bij elke kruising in de opgeslagen historie (gebruik Max of 5Y om meer dan het laatste jaar te zien). Zoom in: de markeringen houden hun grootte. Beweeg de muis naar de kruisingsdag: de regel boven de kaart eindigt met de naam.
4. Sluit de kaart en open een andere: het vakje is nog aangevinkt.
5. Open een aandeel met minder dan 200 dagen historie: het vakje aanvinken toont niets en geeft geen fout.

## 40. ATR-volatiliteitspaneel

```
.venv/bin/python scripts/examples/atr_demo.py pictures/atr.png
```

Offline, verzonnen prijzen. Een aandeel beweegt 40 dagen ongeveer 1 euro per dag, daarna 4 euro per dag, met een gat van 6 euro op dag 50. Hij vinkt het ATR-vakje aan en print het legendalabel en de hovertekst van enkele dagen, controleert de eerste waarde met de hand (1.00), laat zien dat het gat meetelt (de true range is 8.1 waar high − low 4.0 is), zet de periode op 5. `pictures/atr.png` toont de kaart met het paneel (maak eerst de map aan, of laat het argument weg).

In de app (`python -m aexapp`), met de echte data:

1. Dubbelklik een aandeel, vink "ATR 14" aan: onderaan verschijnt een paneel met een bruine lijn, en de datums verhuizen eronder. De legenda in het paneel noemt de nieuwste waarde, bijvoorbeeld `ATR 14: 6.80`.
2. Beweeg de muis over de kaart: de regel erboven eindigt met `ATR 14 ...` voor die dag. Waarden in euro zijn groter voor een duur aandeel dan voor een goedkoop.
3. Zoom of druk 1M: het paneel beweegt mee met de prijskaart, en zijn as past op de dagen in beeld.
4. Verander het getal naast "ATR 14" (bijvoorbeeld naar 5): de lijn volgt de schommelingen sneller en het label zegt `ATR 5`. Laat de muis op het vakje rusten: de tooltip legt het uit. Controleer dat "Indicator guide..." een ATR-sectie heeft.
5. Sluit de kaart en open een andere: het paneel en de periode zijn terug.

## 41. Parabolic SAR

```
.venv/bin/python scripts/examples/sar_demo.py pictures/sar.png
```

Offline, verzonnen prijzen. Een aandeel stijgt 40 dagen, daalt 40 en stijgt weer. Hij vinkt "Parabolic SAR" aan, print hoeveel stippen onder de prijs (80) en erboven (40) staan, de dagen waarop de trend omsloeg (42 en 82) met hun hovertekst, controleert één stip met de hand (99.58), en laat zien dat een factor van 0.10 de stippen dichter bij de prijs zet dan 0.02. `pictures/sar.png` toont de kaart (maak eerst de map aan, of laat het argument weg).

In de app (`python -m aexapp`), met de echte data:

1. Dubbelklik een aandeel, vink "Parabolic SAR" aan: groene stippen verschijnen onder de kaarsen terwijl de prijs stijgt en oranje stippen erboven terwijl hij daalt. Een grotere ruit markeert elke dag dat de stippen naar de andere kant springen. Gebruik 6M of 1Y om meerdere omslagen te zien.
2. Beweeg de muis over de kaart: de regel erboven eindigt met `SAR 98.11 (uptrend)`, en op een omslagdag met `(downtrend, flipped)`.
3. Verander het getal naast "Parabolic SAR" (bijvoorbeeld naar 0.10): de stippen volgen de prijs dichter en slaan vaker om. Het vak gaat niet boven 0.20.
4. Laat de muis op het vakje rusten: de tooltip zegt wat de stippen betekenen. "Indicator guide..." heeft een Parabolic SAR-sectie.
5. Sluit de kaart en open een andere: de stippen en de factor zijn terug.

## 42. Interfacevarianten vergelijken

```
.venv/bin/python scripts/examples/variants_demo.py pictures/variants
```

Offline. Hij kloont de repository naar een tijdelijke map en speelt daar alles af. Hij print de datamap met en zonder `AEXAPP_DATA_DIR`, welke branchnamen worden geaccepteerd en geweigerd, de twee demo-variantbranches, een probe die in de worktree van elke variant wordt gestart (elk ziet zijn eigen datamap en de code van zijn eigen worktree), dat je echte instellingenbestand onaangeroerd is, de vier afbeeldingen die `shots` maakt, en dat `clean` de worktrees en data verwijdert maar niet de branches. `pictures/variants` bevat dan de watchlist en kaart van beide varianten (de tweede heeft een groter lettertype, zodat je ziet welke kolommen hij afknipt).

Met twee echte variantbranches:

1. `.venv/bin/python scripts/variants.py shots feature/task-<n>-<slug>/variant-1 feature/task-<n>-<slug>/variant-2` schrijft vier afbeeldingen naar `<repository>-variants/shots/` (naast de repository). Open ze naast elkaar.
2. `.venv/bin/python scripts/variants.py run feature/task-<n>-<slug>/variant-1 feature/task-<n>-<slug>/variant-2` opent twee AEX-vensters. Verander een instelling in het ene (vink "Software rendering" aan onder "Settings") en open het andere: dat is ongewijzigd, en je gewone app ook.
3. `.venv/bin/python scripts/variants.py clean` verwijdert de worktrees en de gekopieerde data. `git branch` toont nog steeds beide branches.
4. Een branch die niet bestaat, of een naam als `a b`, geeft een duidelijke melding en afsluitcode 1; er wordt niets aangemaakt.

## 43. Toetsenbordbediening van de grafiek

```
.venv/bin/python scripts/examples/keyboard_demo.py pictures/keyboard.png
```

Offline, met verzonnen koersen. Het stuurt echte toetsaanslagen (Links, Rechts, plus, min, Home, End) naar een grafiek en toont na elke aanslag het tijdvenster (eerste dag, laatste dag, aantal dagen), dat daarna geen bereikknop gemarkeerd blijft, dat Ctrl+Links niet door de grafiek wordt overgenomen, dat de grafiek en alle zes de bereikknoppen met Tab te bereiken zijn, en de helptekst van F1. `pictures/keyboard.png` toont de grafiek na inzoomen en terugschuiven.

In de echte app (`.venv/bin/python -m aexapp`, dubbelklik op een aandeel):

1. Druk op Tab tot de grafiek een blauw kader heeft (of klik erop). Links en Rechts verplaatsen de grafiek; de datums op de as schuiven mee. `+` en `-` zoomen in en uit rond het midden. Home toont de oudste dagen, End de nieuwste. Geen enkele bereikknop blijft gemarkeerd.
2. Druk op F1, of Tab naar "Keyboard keys..." en druk op Spatie: een venster toont de toetsen. Sluit het met Enter of Esc.
3. Tab naar een bereikknop (bijvoorbeeld "6M") en druk op Spatie: de grafiek toont dat bereik. Tab naar "SMA 20" en druk op Spatie: het gemiddelde verschijnt. Klik in het vak "Volume average" en druk op de pijl omhoog: het getal verandert en de grafiek beweegt niet.
4. Houd Ctrl ingedrukt en druk op Links: de grafiek beweegt niet.

## 44. Tekst voor schermlezers

```
.venv/bin/python scripts/examples/screen_reader_demo.py pictures/screen-reader.png
```

Offline, met verzonnen koersen. Het vraagt de toegankelijkheidsinterface van Qt, dezelfde die NVDA en Orca gebruiken, wat die zou voorlezen: de trendcel van drie watchlistrijen (ook één zonder data), de samenvatting van een grafiek, de cijfers van de gekozen dag na Shift+Links en Shift+Rechts, hetzelfde met het voortschrijdend gemiddelde en de RSI aan, en dat de grafiek meescrolt als je ver teruggaat. `pictures/screen-reader.png` toont de grafiek.

Met een echte schermlezer (dit is het deel dat de demo niet kan; NVDA op Windows, Orca op Linux, gestart vóór de app):

1. Open de watchlist en ga met de pijltjestoetsen naar de cel "Trend" van een rij. Verwacht: hij leest de bedrijfsnaam, "trend", de pijl, het aantal slotkoersen en het percentage, geen stilte.
2. Open een grafiek. Druk op Tab tot de focus bij de grafiek komt. Verwacht: hij leest de samenvatting ("ASML chart, last close ..., up ... on the day, ... days of history").
3. Druk een paar keer op Shift+Links. Verwacht: elke aanslag leest de datum, de koersen, de verandering, het volume en de waarden van de indicatoren die aanstaan.
4. Druk op F1. Verwacht: de toetsenlijst wordt voorgelezen, inclusief Shift+Links en Shift+Rechts.

Noteer in de taak wat je hoort (en welke schermlezer en versie), want het laatste acceptatiecriterium van taak 59 vraagt erom.

## 45. Tabvolgorde en zichtbare focus

```
.venv/bin/python scripts/examples/focus_order_demo.py pictures/focus.png
```

Offline, met verzonnen koersen. Het drukt de echte Tab-toets door het hoofdvenster, een grafiekvenster en een vergelijkingsvenster en toont elke bediening waarop het landt, met of de bediening er anders uitzag met de focus ("focus mark visible"). Het toont ook dat een nieuw geopende grafiek de focus op het grafiekgebied heeft, en dat na sluiten de focus terug is op de watchlisttabel. `pictures/focus.png` toont een grafiekvenster met het blauwe kader om de grafiek.

In de echte app (`.venv/bin/python -m aexapp`):

1. Open de AEX (via "Indices") en druk daarna in zijn venster herhaaldelijk op Tab. Verwacht: de tabel, dan "Compare selected" (zodra er rijen geselecteerd zijn), "Update now", "Export CSV...", dan de vakjes; Tab blijft niet in de tabel hangen (de pijltjestoetsen bewegen tussen cellen). Elke stop toont een markering en de watchlist toont een blauw kader.
2. Selecteer een rij, druk op Enter of dubbelklik om de grafiek te openen. Verwacht: het grafiekvenster opent met de focus op de grafiek (blauw kader); Tab gaat langs 1M, 3M, 6M, 1Y, 5Y, Max en daarna naar "SMA 20", "EMA 50" en de andere indicatorbedieningen van het paneel. Spatie op een bereikknop toont dat bereik.
3. Sluit het grafiekvenster (Alt+F4, of de sluitknop van het venster). Verwacht: het hoofdvenster is weer actief en de focus staat op de bediening die de grafiek opende.
4. Open "Compare selected" op dezelfde manier: de focus begint op "Relative strength vs AEX", dan de bereikknoppen.

## 46. Grafiekvensters met panelen

```
.venv/bin/python scripts/examples/chart_panels_demo.py pictures
```

Offline, verzonnen prijzen, een tijdelijke database en instellingenbestand. Hij bouwt het venster dat de app opent en print dat een grafiek een eigen venster is en welke panelen hij heeft, de details van het aandeel, de RSI aangezet vanuit het indicatorpaneel, een tweede grafiek als ander venster met eigen details en een andere positie, de indeling na het verbergen van het indicatorpaneel en het verplaatsen van het detailspaneel naar onderen, dezelfde indeling in een grafiek van een nieuw venster uit hetzelfde instellingenbestand, en de reset. `pictures/chart.png` en `pictures/rearranged.png` tonen het (maak de folder eerst aan, of laat het argument weg).

In de app:

1. Dubbelklik een rij, of druk Enter erop: de grafiek opent in een eigen venster. Rechts staan een paneel "Indicators" (elke indicatorbediening, één per regel) en een paneel "Details" (laatste slotkoers, dagverandering, 52-wekenbereik en hoe het aandeel het deed tegen de AEX).
2. Vink "RSI 14" aan in het paneel: de RSI verschijnt onder de grafiek. Open een tweede aandeel: dat is een ander venster, een beetje opzij van het eerste, met zijn eigen bediening en zijn eigen details.
3. Sleep de titelbalk van "Details" naar de onderkant van het venster, verberg "Indicators" met zijn sluitknop (View, Indicators haalt hem terug) en sleep de rand tussen een paneel en de grafiek om het te vergroten of verkleinen. Sluit de grafiek en open een andere: die heeft dezelfde indeling, ook na een herstart van de app. View, Reset layout zet de panelen terug.
4. Druk Ctrl+3: de focus gaat naar "SMA 20" (het paneel wordt eerst getoond als het verborgen was). Druk Ctrl+2: terug naar de grafiek. Tab gaat van de grafiek naar de bereikknoppen en dan langs de bediening van het paneel.
5. "Compare selected" opent nog steeds het gewone vergelijkingsvenster. Zoom één grafiek: de tijdassen van alle open grafieken volgen als "Link time axes" aan staat.

## 47. Nederlandse indicatorgids en tooltips

```
.venv/bin/python scripts/examples/language_demo.py pictures
```

Offline, verzonnen prijzen, een tijdelijk instellingenbestand. Hij print dat Engels en Nederlands dezelfde 18 indicators en 7 woorden uitleggen, de tooltips van RSI en de gidsknop van een kaart zonder bewaarde taal (Engels), wat de gids en dezelfde tooltips zeggen nadat Nederlands is gekozen in het taalvak van de gids, het instellingenbestand (`{'language': 'nl'}`), een nieuwe kaart die in het Nederlands begint, en dat een onbekende taal in het bestand Engels geeft. `pictures/guide-en.png` en `pictures/guide-nl.png` tonen de gids (maak de folder eerst aan, of laat het argument weg).

In de app:

1. Open een kaart en druk op "Indicator guide...": de gids is Engels, met bovenaan een vak "Language".
2. Kies "Nederlands": de titel wordt "Indicatorgids", de hele tekst en de knop Close worden meteen Nederlands ("Indicatoren in gewone woorden", "Wat hij laat zien.", "Hoe je hem leest.", "Houd in gedachten.", "Woorden die hierboven staan"). Sluit de gids en houd de muis boven "RSI 14", "SMA 20" of "Indicator guide...": de tooltips zijn ook Nederlands.
3. Gebruik alleen het toetsenbord: Tab naar het taalvak van de gids, druk op pijl omlaag of omhoog om de taal te wisselen, scrol de tekst met de pijltjes of Page Down, en sluit met Esc.
4. Sluit de kaart en open een andere, of start de app opnieuw: hij is vanaf het begin Nederlands. Schakel in de gids terug naar English om het ongedaan te maken.
5. Controleer dat de Nederlandse tekst geen woord heeft dat je zonder hulp niet begrijpt: "overgekocht", "oververkocht", "trend", "slotkoers" en "handelsdag" worden aan het eind van de gids uitgelegd.
6. Sluit de app, verander `"language": "nl"` in `settings.json` in `"klingon"` (het bestand staat in de datafolder, check 7) en start hem opnieuw: geen fout, alles is Engels.

## 48. Opening gaps

```
.venv/bin/python scripts/examples/gaps_demo.py pictures/gaps.png
```

Offline, verzonnen prijzen. Een aandeel van 60 dagen heeft een gap omhoog van 3.0% op dag 20, een gap omlaag van 4.0% op dag 40 en een dag die precies op de vorige hoogste koers opent (geen gap). Hij vindt de gaps alleen uit de opgeslagen balken (dag 20 en 40), vinkt "Opening gaps" aan (twee vlakitems), print de hovertekst van de gapdagen (`Gap up 3.0% (open 103.93, previous high 100.90)`, `Gap down 4.0% (open 105.47, previous low 109.86)`) en van een dag zonder gap, controleert één grootte met de hand (3.00%), en toont de opgeslagen keuze. `pictures/gaps.png` toont de grafiek (maak eerst de map aan, of laat het argument weg).

In de app (`python -m aexapp`), met de echte data:

1. Dubbelklik een aandeel, vink "Opening gaps" aan. Gebruik 3M of 6M. Een groen vlak over een strook boven een kaars is een dag die opende boven de hoogste koers van de dag ervoor; een oranje vlak onder een kaars is een dag die opende onder de laagste koers van de dag ervoor.
2. Beweeg de muis over de dag na een vlak: de regel boven de grafiek eindigt met `Gap up 2.1% (open ..., previous high ...)` of `Gap down ...`. Op een dag zonder vlak staat zo'n tekst er niet.
3. Vergelijk één gap met de kaarsen: de opening van de dag ligt aan de verre rand van het vlak en de vorige hoogste (of laagste) koers aan de nabije rand. Het percentage is de hoogte van het vlak als deel van die vorige hoogste (of laagste) koers.
4. Haal het vinkje weg: de vlakken verdwijnen. Laat de muis op het vakje rusten: de tooltip zegt wat een gap is. "Indicator guide..." heeft een sectie "Opening gaps".
5. Sluit de kaart en open een andere: de vlakken zijn terug. Zet gerust eerst het netwerk uit: er verandert niets, de gaps komen uit de opgeslagen prijzen.

## 49. Divergence tussen koers en RSI

```
.venv/bin/python scripts/examples/divergence_demo.py pictures/divergence.png
```

Offline, verzonnen prijzen. De koers daalt hard naar 90, veert op en zakt langzaam naar 89 (een lager dieptepunt terwijl de RSI een hoger dieptepunt maakt), en stijgt later naar 110 en kruipt naar 111 (een hoger hoogtepunt met een lager RSI-hoogtepunt). Hij vindt beide uit de opgeslagen slotkoersen en de RSI (dag 28 en 52), vinkt "Divergence" aan (vier items: een gestippelde lijn en een naam per markering) terwijl het RSI-paneel uit blijft, print de hovertekst van de twee dagen (`Bullish divergence (price 89.00 below 90.00, RSI 5 11.6 above 0.0)`, `Bearish divergence (price 110.00 above 109.00, RSI 5 88.2 below 94.0)`) en van een gewone dag, toont dat een look-back van 10 niets vindt omdat de swings 15 balken uit elkaar liggen, en toont de opgeslagen keuze. `pictures/divergence.png` toont de grafiek (maak eerst de map aan, of laat het argument weg).

In de app (`python -m aexapp`), met de echte data:

1. Dubbelklik een aandeel, vink "Divergence" aan. Gebruik 6M of 1Y. Een gestippelde groene lijn onder de koers, met `▲ Bullish divergence`, verbindt twee dieptepunten; een gestippelde oranje lijn erboven, met `▼ Bearish divergence`, verbindt twee hoogtepunten. Vink ook "RSI 14" aan om het RSI-paneel onder de grafiek te zien.
2. Kijk in het RSI-paneel naar de twee dagen van een groene lijn: de koers is lager bij het tweede dieptepunt, de RSI is hoger. Bij een oranje lijn is de koers hoger bij het tweede hoogtepunt en de RSI lager.
3. Beweeg de muis over het einde van een lijn: de regel boven de grafiek eindigt met `Bullish divergence (price ... below ..., RSI 14 ... above ...)`.
4. Verander het getal naast "Divergence" (bijvoorbeeld naar 10, daarna naar 40): een kleiner getal houdt alleen keerpunten dicht bij elkaar, een groter getal vindt meer markeringen. Het vak blijft tussen 5 en 100.
5. Laat de muis op het vakje rusten: de tooltip zegt wat een divergence is. "Indicator guide..." heeft een sectie "Divergence" en een woord in de woordenlijst. Sluit de kaart en open een andere: de markeringen en het getal zijn terug.

## 50. ADX-paneel voor trendsterkte

```
.venv/bin/python scripts/examples/adx_demo.py pictures/adx.png
```

Offline, verzonnen prijzen. Een aandeel beweegt 50 dagen zijwaarts, stijgt 50 dagen gestaag en beweegt daarna weer 40 dagen zijwaarts. Hij vinkt "ADX 14" aan en print de legenda (`ADX 14: 15.9`, `+DI: 23.9`, `-DI: 24.2`), de hovertekst van een zijwaartse dag (`ADX 14 5.2 weak (+DI 24.8, -DI 21.5)`) en van een dag in de stijging (`ADX 14 64.8 strong (+DI 40.3, -DI 7.7)`), controleert de eerste +DI met de hand (21.93, op dag 14) en toont dat de eerste ADX op dag 27 komt (2 × periode − 1), de gestreepte lijn bij 25, dat periode 7 de eerste ADX op dag 13 geeft, de opgeslagen keuze. `pictures/adx.png` toont de grafiek (maak eerst de map aan, of laat het argument weg).

In de app (`python -m aexapp`), met de echte data:

1. Dubbelklik een aandeel, vink "ADX 14" aan. Onderaan verschijnt een paneel met een dikke zwarte lijn (ADX), een gestreepte groene lijn (+DI), een gestippelde oranje lijn (-DI) en een gestreepte grijze lijn bij 25. Gebruik 1Y om meerdere trends te zien.
2. Zoek een stuk waar de koers gestaag stijgt of daalt: de zwarte lijn klimt boven de grijze lijn. Waar de koers alleen wiebelt, blijft hij eronder. Controleer dat de groene lijn boven de oranje ligt terwijl de koers stijgt en eronder terwijl hij daalt.
3. Beweeg de muis over de grafiek: de regel erboven eindigt met `ADX 14 27.3 strong (+DI ..., -DI ...)`, of `weak` bij 25 of lager. Vroeg in de geschiedenis eindigt hij met `ADX 14 -`.
4. Verander het getal naast "ADX 14" (bijvoorbeeld naar 7): de lijnen reageren sneller. Het vak blijft tussen 2 en 100. Zoom de prijskaart: het paneel beweegt mee.
5. Laat de muis op het vakje rusten: de tooltip zegt wat de ADX vertelt. "Indicator guide..." heeft een sectie "ADX (trendsterkte)". Sluit de kaart en open een andere: het paneel en het getal zijn terug.

## 51. Stochastic Oscillator-paneel

```
.venv/bin/python scripts/examples/stochastic_demo.py pictures/stochastic.png
```

Offline, verzonnen prijzen. Een aandeel zwaait 140 dagen in golven op en neer. Hij vinkt "Stochastic 14/3/3" aan en print de legenda (`%K: 59.6`, `%D: 71.1`), de hovertekst van een dag bij een top (`Stochastic 14/3/3 %K 92.4 overbought %D 92.1`) en bij een bodem (`... %K 8.3 oversold %D 8.5`), controleert de eerste %K met de hand (33.66, op dag 15 = k + smooth − 2) en toont dat de eerste %D twee dagen later komt, de gestreepte lijnen bij 20 en 80, dat periodes 5/3/1 de eerste %K op dag 4 geven, de opgeslagen keuze. `pictures/stochastic.png` toont de grafiek (maak eerst de map aan, of laat het argument weg).

In de app (`python -m aexapp`), met de echte data:

1. Dubbelklik een aandeel, vink "Stochastic 14/3/3" aan. Onderaan verschijnt een paneel met een dikke blauwe lijn (%K), een gestreepte oranje lijn (%D) en gestreepte grijze lijnen bij 20 en 80. Gebruik 1Y om meerdere zwaaien te zien.
2. Zoek een top in de prijskaart: de blauwe lijn zit dicht bij of boven de bovenste grijze lijn. Bij een dal zit hij dicht bij of onder de onderste. De oranje lijn volgt de blauwe iets later.
3. Beweeg de muis over de grafiek: de regel erboven eindigt met `Stochastic 14/3/3 %K 85.2 overbought %D 78.0`, of `oversold` onder 20. Vroeg in de geschiedenis eindigt hij met `%K - %D -`.
4. Druk op de instellingenknop naast Stochastic en verander een getal (bijvoorbeeld de %K-periode naar 5, of de afvlakking naar 1): de lijnen reageren sneller. Elk vak blijft tussen 1 en 100 en Cancel verandert niets. Zoom de prijskaart: het paneel beweegt mee.
5. Laat de muis op het vakje rusten: de tooltip zegt wat de oscillator vertelt. "Indicator guide..." heeft een sectie "Stochastic (positie in de recente bandbreedte)". Sluit de kaart en open een andere: het paneel en de getallen zijn terug.

## 52. Candlestick patterns

```
.venv/bin/python scripts/examples/patterns_demo.py pictures/patterns.png
```

Offline, verzonnen prijzen. Een koers daalt, stijgt en daalt weer, met één voorbeeld van elke vorm erin gezet. Het script print wat uit de opgeslagen balken alleen wordt gevonden (hammer op dag 8, bullish engulfing op 11, doji op 18, hanging man op 20, shooting star op 22, bearish engulfing op 24), vinkt "Candlestick patterns" aan en telt drie groepen tekens (6 tekens), print de hovertekst van elk (`Hammer (bullish)`, `Doji (neutral)`, ...) en van een dag zonder patroon, controleert de hammer met de hand aan de regel (lijf 0.40 van een bandbreedte van 2.10, onderste schaduw 1.60), en toont de opgeslagen keuze. `pictures/patterns.png` toont de grafiek (maak eerst de map aan, of laat het argument weg).

In de app (`python -m aexapp`), met de echte data:

1. Dubbelklik een aandeel, vink "Candlestick patterns" aan. Naast sommige kaarsen verschijnen kleine tekens: groene driehoeken omhoog onder een kaars, oranje driehoeken omlaag erboven, grijze ruiten boven een kaars. Gebruik 3M of 6M zodat de kaarsen groot genoeg zijn om te zien.
2. Beweeg de muis over een gemarkeerde kaars: de regel boven de grafiek eindigt met de naam en de kant, bijvoorbeeld `Hammer (bullish)` of `Bearish engulfing (bearish)`. Bij een kaars zonder teken eindigt hij zoals gewoonlijk.
3. Controleer er een op het oog. Een doji heeft een open en een close die bijna even hoog liggen. Een hammer heeft een klein lijf bovenin en een lange staart omlaag, na een paar dalende dagen; dezelfde kaars na stijgende dagen is een hanging man. Bij een engulfing-paar bedekt het lijf van de tweede dag het hele lijf van de eerste, in de tegenovergestelde kleur.
4. Haal het vinkje weg: de tekens verdwijnen en de hovertekst heeft geen patroonnaam.
5. Laat de muis op het vakje rusten: de tooltip zegt wat de tekens zijn. "Indicator guide..." heeft een sectie "Candlestick patterns". Sluit de kaart en open een andere: de tekens zijn terug.

## 53. On-Balance Volume-paneel

```
.venv/bin/python scripts/examples/obv_demo.py pictures/obv.png
```

Offline, verzonnen prijzen. Een aandeel stijgt 120 dagen in een patroon van twee stijgende dagen en één dalende. In de eerste 60 dagen is de drukke handel op de stijgende dagen, in de volgende 60 op de dalende dagen, zodat de koers blijft klimmen terwijl de lijn omlaag draait. Het script vinkt "On-Balance Volume" aan en print de eerste zeven waarden met de hand en uit de grafiek (`0, 500000, 400000, 900000, 1400000, 1300000, 1800000`, dezelfde), de hovertekst van drie dagen (`OBV 500k`, `OBV 400k`, `OBV 13.80M`), het meningsverschil (de lijn piekt op dag 61 op 17,700,000 met de koers op 126.0; op de laatste dag is de koers 148.0, 22.0 hoger, en de lijn 11,500,000), dat het paneel de tijdas deelt, de opgeslagen keuze (`{'on': True}`), en dat een index zonder volume een leeg paneel krijgt (`OBV (no volume)`). `pictures/obv.png` toont de grafiek (maak eerst de map aan, of laat het argument weg).

In de app (`python -m aexapp`), met de echte gegevens:

1. Dubbelklik een aandeel, vink "On-Balance Volume" aan. Onderaan verschijnt een paneel met één dikke lijn, die op de eerste dag bij 0 begint, en een dunne grijze lijn bij 0. Gebruik 1Y of 5Y om de vorm te zien.
2. Kijk recht naar beneden door de grafiek. Als de koers stijgt, stijgt de lijn meestal ook. Zoek een stuk waar de koers een nieuw hoogtepunt haalt en de lijn niet (of andersom): dat is het meningsverschil waar het paneel voor is.
3. Beweeg de muis over de grafiek: de regel erboven eindigt met `OBV 1.25M` (of `-350k`). Op de eerste dag is het `OBV 0`. De getallen op de as zijn ook kort (`15.0M`).
4. Zoom de koersgrafiek (1M, daarna Max): het paneel beweegt mee en zijn verticale schaal past bij de dagen in beeld. Open de AEX-index: die heeft geen volume, dus het paneel is leeg en de as zegt `OBV (no volume)`.
5. Houd de muis op het vakje: de tooltip zegt wat de lijn is. "Indicator guide..." heeft een sectie "On-Balance Volume (lopend saldo van het volume)". Sluit de grafiek en open een andere: het paneel is terug.

## 54. Price levels

```
.venv/bin/python scripts/examples/levels_demo.py pictures/levels.png
```

Offline, verzonnen prijzen. Een aandeel zwaait 150 dagen tussen ongeveer 90 en 110. Het script vinkt de drie vakjes één voor één aan en print de lijnen die elk tekent met hun labels (`Resistance 111.13` en `Support 88.83`; `R2 99.20`, `R1 98.40`, `PP 97.60`, `S1 96.80`, `S2 96.00`; `38.2% 102.71`, `50.0% 100.04`, `61.8% 97.37`), controleert de pivot points en de Fibonacci-niveaus met de hand aan de formules (dezelfde getallen), kiest de dagen 20 tot 60 voor de beweging (high 110.91, low 88.78), vinkt één soort uit en laat zien dat de andere twee blijven, print de zin die een schermlezer krijgt, en toont de opgeslagen keuze (`{'on': True, 'start': '2026-01-25', 'end': '2026-03-06'}`). `pictures/levels.png` toont de grafiek (maak eerst de map aan, of laat het argument weg).

In de app (`python -m aexapp`), met de echte gegevens:

1. Dubbelklik een aandeel, vink "Support and resistance" aan. Gestreepte lijnen verschijnen over de koersgrafiek, oranje boven de laatste koers en groen eronder, elk met het label `Resistance 111.13` of `Support 88.83`. Gebruik 1Y om de bewegingen te zien waar ze vandaan komen: de koers keerde bij of vlak bij elke lijn meer dan eens.
2. Vink "Pivot points" aan: vijf gestippelde lijnen `R2`, `R1`, `PP`, `S1` en `S2` verschijnen, elk met zijn koers als label. Controleer `PP` met de hand: tel de hoogste, de laagste en de slotkoers van de laatste dag op (beweeg de muis over de laatste kaars) en deel door 3.
3. Vink "Fibonacci" aan: drie paarse streep-stippellijnen bij 38,2%, 50,0% en 61,8% van de beweging tussen de hoogste en de laagste koers van de laatste 120 dagen. Druk op de instellingenknop naast Fibonacci, vink "Choose the days of the swing myself" aan, kies twee dagen rond een duidelijke top en een duidelijk dal en druk OK: de lijnen verschuiven naar die beweging. Cancel verandert niets.
4. Vink één vakje uit: alleen die soort verdwijnt. Zoom de koersgrafiek (1M, daarna Max): de lijnen blijven en de koersschaal wordt niet uitgerekt door een lijn ver weg.
5. Houd de muis op elk vakje: de tooltip zegt wat de lijnen zijn. "Indicator guide..." heeft de secties "Support and resistance", "Pivot points" en "Fibonacci levels". Sluit de grafiek en open een andere: de lijnen en de gekozen beweging zijn terug.

## 55. De eigen naam van de app

```bash
python scripts/examples/branding_demo.py
python -m aexapp
```

Het eerste toont waar de naam wordt gebruikt; het tweede opent een venster met de titel "AI-mij - Adorper Investerings Maatschappij". De opgeslagen prijzen en je watchlist zijn dezelfde als eerst, want de datamap is niet verplaatst. Op Windows geeft installeren over een oudere AexApp één regel in de lijst met geïnstalleerde programma's en geen snelkoppeling `AexApp` meer.

## 56. De startpagina

```bash
python scripts/examples/start_page_demo.py
python -m aexapp
```

Het eerste loopt door de pagina's met verzonnen koersen. In de app: hij opent met het bedrijfslogo en de knoppen "Indices" en "Settings", met links "Markets" en rechts het paneel "My shortlist". "Indices" toont de AEX en de DAX met hun aantal aandelen; "AEX" daar toont de index en al zijn aandelen. De index opent in een eigen venster, dat Esc sluit; "Start page" (of Esc) gaat van de lijst naar de startpagina. De shortlist toont de aandelen die je eerder koos, of zegt dat je er geen hebt en biedt "Choose stocks..." aan. Met alleen het toetsenbord: Tab wisselt tussen de knoppen en Enter opent er een. "Update now" staat op elke pagina.

## 57. Het instellingenscherm voor indicatoren

```bash
python scripts/examples/indicator_screen_demo.py
python -m aexapp
```

Het eerste schakelt indicatoren uit en weer aan op verzonnen koersen en toont wat een open en een nieuwe grafiek laten zien. In de app: druk op "Settings" op de startpagina en dan op "Indicator settings..."; alles is aangevinkt. Haal "MACD" weg, sluit met Esc en open de grafiek van een aandeel: er is geen MACD te kiezen. Vink "RSI" en "SMA" aan in de grafiek. Druk bij de open grafiek op zijn knop "Indicator settings..." en haal "RSI" weg: de bediening en het paneel verdwijnen meteen. Vink hem weer aan: beide komen terug, nog steeds aan. Sluit en start de app opnieuw: de keuze is dezelfde.

## 58. Een volle grafiek

```bash
python scripts/examples/crowded_chart_demo.py
python -m aexapp
```

Het eerste zet alle zes panelen aan in een venster van 1000 bij 640 en toont de hoogtes bovenaan en onderaan de schuifbalk, en in een hoog venster. In de app: open een grafiek en vink in het paneel "Indicators" elk paneel aan. De koersgrafiek blijft groot; een schuifbalk naast de grafiek toont de andere panelen, net als de pijltjes omhoog en omlaag als de grafiek het blauwe kader heeft. Het muiswiel boven de grafiek zoomt nog steeds. Maak het venster hoger: de schuifbalk verdwijnt als alles past.

## 59. De DAX

```bash
python scripts/examples/dax_demo.py
python -m aexapp
```

Het eerste toont, met verzonnen koersen, de twee overzichten, de kolomkoppen van elk, een gemengde shortlist op de startpagina, en de twee vergelijkingsvensters. In de app:

1. De startpagina heeft "Indices" en je shortlist; "Indices" toont "AEX" en "DAX". De eerste start na deze wijziging downloadt de geschiedenis van de 41 DAX-instrumenten, wat een paar minuten duurt.
2. Druk op "DAX": de index en 40 aandelen, met de kolommen "vs DAX 1M", "vs DAX 3M" en "vs DAX 1Y".
3. Selecteer een aandeel en druk op "Compare selected": de DAX is de gestreepte lijn.
4. Zet een AEX- en een DAX-aandeel op je shortlist: de details van elke grafiek noemen zijn eigen index, en de twee vergelijken gebruikt de AEX.

## 60. Het scherm om een index te kiezen

```bash
python scripts/examples/start_page_demo.py
python -m aexapp
```

In de app:

1. De startpagina heeft één knop "Indices". Die toont "AEX (30 stocks)", "AMX (25 stocks)", "AMS Next 20 (20 stocks)" en "DAX (40 stocks)".
2. Kies "DAX" en druk dan op Esc: het venster sluit en de focus staat op "DAX" in de lijst. Druk nog eens op Esc voor de startpagina.
3. Doe hetzelfde met alleen het toetsenbord: Tab wisselt tussen de knoppen en Enter opent er een.

## 61. De shortlist op de startpagina

```bash
python scripts/examples/start_page_demo.py
python -m aexapp
```

In de app:

1. Met niets gekozen zegt de startpagina dat onder "My shortlist" en biedt hij "Choose stocks..." aan. Vink drie aandelen aan en druk op OK: ze staan er meteen, met naam, slotkoers, verandering en trend.
2. Selecteer een rij en druk op Enter, of dubbelklik erop: de grafiek opent. Selecteer twee rijen en druk op "Compare selected".
3. Verbreek het netwerk en start opnieuw: de rijen tonen de opgeslagen koersen.
4. Maak het venster laag: de lijst krijgt een schuifbalk, en de knoppen blijven in beeld.

## 62. Kiezen wat bij het starten wordt opgehaald

```bash
python scripts/examples/startup_download_demo.py
python -m aexapp
```

Het eerste toont hoeveel instrumenten elke keuze van de vakjes ophaalt. In de app:

1. Open "Indices". Bij elke index en bij "My shortlist" is "Download at startup" aangevinkt. Vink "DAX" uit, sluit de app en start hem opnieuw: het voortgangsvenster haalt de DAX niet op, en het vakje is nog uitgevinkt.
2. Vink alles uit en start opnieuw: geen voortgangsvenster, en de opgeslagen koersen verschijnen met "Data as of <date>".
3. Open een index waarvan je de koersen nooit hebt opgehaald (het makkelijkst met een lege datamap, zie check 7, en een vakje dat voor de eerste download is uitgevinkt): hij zegt dat er geen koersen zijn opgeslagen, en "Download" haalt die index op.
4. In een indexoverzicht haalt "Update now" die index op, ook als hij is uitgevinkt.

## 63. Kiezen welke indexen je gebruikt

```bash
python scripts/examples/index_choice_demo.py
python -m aexapp
```

Het eerste toont wat kan worden geopend, opgehaald en gekozen naarmate indexen worden uitgevinkt. In de app:

1. Open "Indices" en vink "Use" uit bij "DAX": de knop wordt grijs en gestreept, en het vakje "Download at startup" ernaast wordt grijs.
2. Ga naar de startpagina en druk op "Edit shortlist...": Duitse aandelen staan er niet bij, behalve die je al had aangevinkt.
3. Sluit en start de app: de DAX is nog niet in gebruik en wordt niet opgehaald.
4. Vink "Use" bij "DAX" weer aan, met het netwerk uit: het overzicht toont meteen de opgeslagen koersen.
5. Vink beide uit: het scherm zegt dat er geen index in gebruik is, en je shortlist werkt nog.

## 64. Het logo en het pictogram

```bash
python scripts/examples/logo_demo.py
python -m aexapp
```

In de app:

1. De startpagina toont het wapenschild met het motto "VAST OP DE WIERDE" en de bedrijfsnaam ernaast, linksboven, met "Indices" en "Settings" rechtsboven.
2. Het venster en de taakbalk dragen het schild met de grafiek en het water. Bij uitvoeren vanuit de broncode kan Windows op de taakbalk het pictogram van Python tonen.
3. Op Windows, na installeren: het setupprogramma, de Startmenu-vermelding en de snelkoppeling op het bureaublad hebben hetzelfde schild.
4. Met een schermlezer wordt het logo als de bedrijfsnaam voorgelezen.

## 65. Het shortlistpaneel

```bash
python scripts/examples/shortlist_panel_demo.py
python -m aexapp
```

In de app:

1. Het logo en de knoppen staan links, "My shortlist" rechts.
2. Druk op de strook met de pijl naast het paneel: het schuift zijwaarts weg tot een smalle strook waarop "My shortlist" staat, en het logo komt midden op de pagina.
3. Sluit de app en start hem opnieuw: het paneel is nog ingevouwen. Druk op de strook om het uit te vouwen.
4. Met alleen het toetsenbord: Tab naar de strook en druk op Enter of spatie.
5. Open "Indices" en een index: de lijst en het venster van de index gebruiken de hele breedte en hebben geen strook.

## 66. De huiskleuren

```bash
python scripts/examples/theme_demo.py
python -m aexapp
```

Het eerste print hoe leesbaar de kleurparen zijn. In de app:

1. De vensters zijn kalkwit met donkergroene tekst, tabelkoppen donkergroen met een gouden lijn, en koppen zoals "My shortlist" gebruiken de letter van het logo.
2. Selecteer een rij: die wordt lichtgroen, en de pijlen, tekens en trendlijnen blijven leesbaar.
3. Tab door een scherm: de bediening met de focus heeft een duidelijk kader.
4. Zet de computer op een donker thema en start de app opnieuw: hij ziet er hetzelfde uit.
5. Open een grafiek: het venster en de grafiek hebben de huiskleuren.

## 67. De grafieken in de huiskleuren

```bash
.venv/bin/python scripts/examples/chart_colours_demo.py
```

Het eerste toont hoe goed de lijnkleuren afsteken. In de app:

1. Open een grafiek. De achtergrond heeft de lichte krijtkleur en de assen zijn donkergroen.
2. Stijgende candles zijn hol en dalende gevuld. Dagen met een volumepiek hebben donkere staven, andere dagen lichte.
3. Zet SMA, EMA, de Bollinger Bands en de RSI aan. Elke lijn staat met naam in een legenda, en de EMA is gestreept.
4. Beweeg de muis over de grafiek: het gestreepte dradenkruis en het raster zijn te zien. Zet in het paneel "Indicators" steun en weerstand aan: de labels zijn leesbaar.
5. Selecteer een paar aandelen en kies "Compare selected". De index is een dikke gestreepte lijn en elk aandeel heeft een eigen kleur en streepstijl, ook met "Relative strength" aangevinkt.
6. Zet software rendering aan en start opnieuw: de grafieken zien er hetzelfde uit, met minder vloeiende lijnen.

## 68. Meer indices

```bash
.venv/bin/python scripts/examples/more_indices_demo.py
```

Het eerste loopt het door met verzonnen koersen. In de app:

1. Kies "Indices". De lijst heeft de kopjes "Netherlands" en "Germany". "AMX (25 stocks)" en "AMS Next 20 (20 stocks)" zijn grijs, en "Use" is niet aangevinkt.
2. Vink "Use" aan voor de AMX met het toetsenbord (Tab ernaartoe, dan de spatiebalk). Open de AMX: hij biedt aan de koersen te downloaden.
3. Download ze, dubbelklik een aandeel, en vergelijk twee aandelen: de andere lijn is de AMX.
4. Sluit de app en start hem opnieuw: de AMX is nog aangevinkt.
5. Open de AEX: die heeft 30 aandelen.

## 69. De Europese indices

```bash
.venv/bin/python scripts/examples/more_indices_demo.py
```

De demo noemt elke index en toont een koers uit Londen in pence. In de app:

1. Kies "Indices" en scroll: er zijn zeven regio's, en alleen de AEX en DAX zijn in gebruik.
2. Vink "Use" aan voor de "CAC 40", open hem en download de koersen. De aandelen worden met de CAC 40 vergeleken.
3. Vink "Use" aan voor de "FTSE 100" en download hem. Achter de koersen staat "GBp", en de prijsas van een grafiek zegt hetzelfde.
4. Vink "Use" aan voor de "Stoxx 600" en start de download. Stop hem halverwege met de annuleerknop en druk dan "Update now": hij gaat verder met wat ontbreekt.

## 70. Amerikaanse en wereldindices

```bash
.venv/bin/python scripts/examples/world_indices_demo.py
```

De demo noemt de nieuwe indices, toont een koers in yen en de vraag vóór een grote download. In de app:

1. Kies "Indices" en scroll naar "United States" en "Rest of the world". Niets daar is in gebruik.
2. Vink "Use" aan voor de "Dow Jones", open hem en download de koersen. `AAPL` wordt daar met de Dow Jones vergeleken, en elders met de S&P 500.
3. Vink "Use" aan voor de "Nikkei 225" en download hem. Achter de koersen staat "JPY".
4. Vink "Use" aan voor de "Russell 2000" en druk erin op "Update now". De app zegt hoeveel instrumenten hij gaat downloaden en vraagt of hij door moet gaan. Kies "No": er wordt niets gedownload.
5. Kies "Yes", stop na een tijdje met de annuleerknop en druk opnieuw op "Update now": wat nog geen koersen heeft, wordt eerst opgehaald.

## 71. De indicatortaal: fouten

```bash
.venv/bin/python scripts/examples/custom_indicator_demo.py
```

De demo leest de voorbeelden van de [specificatie](indicator-language.md) en een paar scripts met een fout of iets wat niet mag. Bij elk daarvan hoor je het regelnummer en een gewone reden te zien.

## 72. De indicatortaal: waarden

```bash
.venv/bin/python scripts/examples/custom_indicator_demo.py
```

De demo rekent ook elk voorbeeld van de specificatie uit op verzonnen koersen en print de laatste waarde van elke lijn. Een script dat door nul deelt geeft geen waarde, geen fout.

## 73. Een eigen indicator schrijven

```bash
.venv/bin/python scripts/examples/custom_indicator_demo.py picture.png
```

De demo schrijft een plaatje van een grafiek met twee eigen indicatoren. In de app:

1. Open een grafiek en kies "My indicators..." in het paneel "Indicators". Het voorbeeldscript is correct en de tabel toont de waarden.
2. Verander `close` in `clos`: het regelnummer en de reden verschijnen terwijl je typt, en "Save" is grijs.
3. Herstel het, geef een naam en kies "Save". Het wordt meteen getekend en heeft een vinkje. Haal het weg en zet het terug.
4. Kies "New", schrijf `panel(high - low, "Range")` en sla op: het krijgt een paneel onder de grafiek.
5. Open "Indicator settings...": beide staan onder "My own indicators". Haal er een weg: zijn vinkje en zijn lijn verdwijnen uit de grafiek, en het script blijft.

## 74. Indicatoren bewaren, exporteren en importeren

```bash
.venv/bin/python scripts/examples/custom_indicator_demo.py
```

De demo slaat een indicator op in een tijdelijk instellingenbestand, exporteert hem en importeert hem weer. In de app:

1. Sluit de app en start hem opnieuw: je indicatoren zijn er nog, aangevinkt zoals je ze achterliet.
2. Kies in "My indicators..." er een en "Export...". Open het bestand in een teksteditor: het is je script met de naam erboven.
3. Verwijder de indicator, kies "Import..." en kies het bestand: hij is terug.
4. Importeer een bestand dat geen indicator is, zoals een plaatje: een melding zegt waarom, en er verandert niets.

## 75. De hulp van de indicatortaal

```bash
.venv/bin/python scripts/examples/custom_indicator_demo.py
```

In de app:

1. Kies in "My indicators..." "Help": de [naslag](indicator-reference.md) opent in de taal van de indicatorgids.
2. Wissel van taal in het vak bovenaan.
3. Kopieer een voorbeeld naar het scriptvak: het is correct en de preview toont waarden.

## 76. De lijst van indexen opent meteen

```bash
.venv/bin/python scripts/examples/fast_index_list_demo.py
```

In de app:

1. Start de app. De eerste keer na deze update kan een korte melding zeggen dat de koersdatabase wordt voorbereid.
2. Druk op "Indices": de lijst verschijnt meteen, met "Data as of" onderaan.
3. Druk op Esc: de startpagina is meteen terug.

## 77. Het marktoverzicht op de startpagina

```bash
.venv/bin/python scripts/examples/market_overview_demo.py
```

In de app:

1. De startpagina toont "Markets" met een regel voor elke index die je gebruikt, en "My shortlist" ernaast.
2. Dubbelklik op een regel, of selecteer hem en druk op Enter, voor die index, in een eigen venster; Esc sluit het en brengt je terug op dezelfde regel.
3. Vouw de shortlist weg: "Markets" krijgt de breedte.
4. Druk op "Settings": daar staan de gekoppelde tijdassen, software-rendering en "Indicator settings...".
5. Haal onder "Indices" bij een index "Use" weg en ga terug: zijn regel is weg.

## 78. Meerdere downloads tegelijk

```bash
.venv/bin/python scripts/examples/parallel_download_demo.py
```

In de app:

1. Vink onder "Indices" bij een grote index "Use" en "Download at startup" aan en start de app opnieuw.
2. De voortgangsbalk telt veel sneller dan voorheen; je kunt intussen grafieken bekijken.
3. Druk op Annuleer: de balk sluit binnen enkele seconden en wat binnen was is opgeslagen.
4. Druk op "Update now": hij gaat verder met wat ontbreekt.

## 79. Elke index in een eigen venster

```bash
.venv/bin/python scripts/examples/index_windows_demo.py
```

In de app:

1. Druk op "Indices" en kies "AEX" en daarna "DAX": er openen twee vensters, elk met zijn index als titel, en de lijst blijft staan.
2. Kies "AEX" nog eens: zijn venster komt naar voren en er opent geen tweede.
3. Open een grafiek, vergelijk twee aandelen en exporteer vanuit het DAX-venster: alles gaat over de DAX.
4. Druk in het ene venster op "Update now" en daarna in het andere: het tweede zegt dat er een download loopt, en beide tonen de nieuwe koersen als die klaar is.
5. Druk in een indexvenster op Esc: het sluit en de focus staat op die index in de lijst. Vink "Use" uit bij een index die open is: zijn venster sluit.
6. Sluit het hoofdvenster: elk indexvenster sluit en de app stopt.

## Bekende gedragingen om van op de hoogte te zijn

- De rij van de nieuwste dag kan een onafgemaakte dag zijn. Yahoo rapporteert intraday waarden tot de beurs sluit, en de volgende refresh overschrijft de rij: de update haalt altijd de laatst opgeslagen dag en de week daarvoor opnieuw op.
- Yahoo slaat soms een dag over voor een symbool (bijvoorbeeld `^AEX` op 2026-12-22, gevonden door de coverage check). Dit is een datагап, geen bug in de app.
- De index heeft volume `0`, niet leeg.
- Yahoo is officieus, kan zonder kennisgeving kapot gaan, en kan je rate limite-n als je de checks veel keer op een rij uitvoert (`RateLimitedError`). Wacht een paar minuten en probeer opnieuw.
