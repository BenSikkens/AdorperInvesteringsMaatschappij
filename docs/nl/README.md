# Documentatie

| Document | Lees het om |
|---|---|
| [Aan de slag](getting-started.md) | Installeer het project, voer de tests en de linter uit |
| [Uitproberen](trying-it-out.md) | Test wat er is gebouwd, stap voor stap met de hand |
| [Architectuur](architecture.md) | Begrijp de lagen, het schema en de regels |
| [Dataverificatie](data-verification.md) | Zie hoe de instrumentenlijst en Yahoo-prijzen zijn geverifieerd, en steek tegen Euronext na |
| [Bouwen](building.md) | Bouw de verpakte app (PyInstaller one-folder) lokaal of op GitHub's Windows runner |
| [Installatiehandleiding](installation-how-to.md) | Controleer de specs van de doel-PC voor taak 1 (architectuur, RAM, Windows-build) |
| [scripts/examples/](../../scripts/examples/README.md) | Uitvoerbare voorbeelden, één per functie (de meeste werken offline; elk meldt of het internet nodig heeft) |

Achtergrond en beslissingen: [AEX-design-decisions.md](../../AEX-design-decisions.md). Contributieregels: [AGENTS.md](../../AGENTS.md).

## Wat er vandaag bestaat

`python -m aexapp` opent de app: een watchlist met sparklines, candlestick- en vergelijkingskaarten met technische indicatoren, en er kan een Windows-installer van worden gebouwd. De datalaag erachter kan ook vanuit Python worden gebruikt:

- **Instrumentenlijst** (taak 8): de AEX-index en zijn aandelen, gelezen uit een CSV-bestand.
- **Yahoo-databron** (taak 7): dagelijkse prijzen van Yahoo Finance, met getypeerde fouten.
- **Prijzensregister** (taak 6): SQLite-opslag van instrumenten en dagelijkse prijzen.
- **Initiële historie-laden** (taak 9): `python -m aexapp.history` downloadt de volledige historie van elk instrument.
- **Incrementiële update** (taak 10): `python -m aexapp.history --update` haalt alleen de dagen op die missing zijn sinds de laatst opgeslagen dag, en een voortgangsvenster voert het uit in een achtergrondthread.
- **Offline- en faalgedrag** (taak 11): `refresh()` gooit nooit een fout; de app houdt zijn opgeslagen data en een banner zegt "Databron niet beschikbaar" met de datum van de laatste succesvolle update.
- **Logging** (taak 34): alles wat de datalaag doet of waar het niet in slaagt, wordt geschreven naar `aexapp.log` in de per-gebruiker datafolder; de UI toont alleen berichten in gewone taal.
- **Instellingenopslag** (taak 35): voorkeuren zoals de watchlist-selectie worden als JSON bewaard in de per-gebruiker datafolder en overleven herstarts en herinstallaties; een beschadigd bestand stopt de app nooit.
- **Dataverificatie** (taak 2): `python -m aexapp.checks coverage` verifieert dat elke ticker prijzen teruggeeft en lijst hiaten op; `python -m aexapp.checks compare FILE` vergelijkt closes met Euronext-waarden die je zelf opgeeft.
- **Watchlist-tabel** (taak 13): `python -m aexapp` opent een venster met naam, symbool, laatste close, verandering % (▲ / ▼ / ■, leesbaar zonder kleur) en datum; kolommen sorteerbaar; opgeslagen data verschijnt direct en de update draait op de achtergrond.
- **Windows-buildpijplijn** (taak 23): `python scripts/build.py` bouwt de one-folder app en test hem met `--self-check`; een GitHub-workflow doet hetzelfde op Windows en houdt het resultaat als download.
- **Niet-beursdagen en gecorrigeerde historie** (taak 12): een update in het weekend of op een feestdag is geen fout, en wanneer een split of dividend Yahoo older prijzen herstelt, merkt de update dat op en laadt de volledige historie van dat instrument opnieuw, zodat gecorrigeerde closes kloppen.
- **Indicator-module** (taak 38): `aexapp.indicators` berekent SMA, EMA, RSI, Bollinger Bands en MACD uit closes, als gewone lijsten uitgelijnd met de datums (`None` zolang er te weinig data is).
- **Prefilled database** (taak 26): `python -m aexapp.seed build` maakt een startdatabase (ongeveer 14 MB, 26 instrumenten, volledige historie); als hij met de app wordt meegebouwd, kopieert de eerste start hem erin wanneer er geen database bestaat, zodat grafieken direct werken en de normale refresh de nieuwste dagen toevoegt. Hij vervangt nooit een bestaande database. Niet in de GitHub-build (Yahoo-data is alleen voor persoonlijk gebruik). Zie [building.md](building.md).
- **Installatieprogramma** (taak 24): `packaging/installer.iss` bouwt `AexApp-Setup-<versie>.exe` met Inno Setup vanuit de one-folder build (per gebruiker, Start menu-snelkoppeling, upgrade ter plaatse, uninstall bewaart je data tenzij je Ja zegt). De `build` workflow op GitHub bouwt en test hem; hij is nog niet op Windows uitgevoerd. Zie [building.md](building.md).
- **CSV-export** (taak 33): "Export CSV..." onder de watchlist bewaart de opgeslagen prijzen van alle instrumenten, of van de geselecteerde rijen, als CSV-bestand (puntkomma, decimale komma, ISO-datums), dat direct opent in Excel of LibreOffice. Het werkt offline.
- **Waarschuwing voor verouderde data** (taak 61): als de nieuwste opgeslagen prijs meer dan 3 dagen oud is (`stale_after_days` in `settings.json`), zegt de banner "Prices may be out of date", noemt de datum en stelt voor de verbinding te controleren en op "Update now" te drukken, ook als de databron antwoordde. Een mislukte update houdt zijn eigen bericht "Data source unavailable".
- **Eerste-start-ervaring** (taak 36): zonder opgeslagen prijzen toont de app een welkomstscherm dat uitlegt wat hij doet en aanbiedt de historie te downloaden; de download toont voortgang per instrument en kan worden geannuleerd (wat al is geladen blijft), en de knop "Update now", of de volgende start, gaat verder waar hij stopte.
- **Opgeslagen indicatorkeuzes** (taak 43): welke indicators aan staan, per soort (overlays op de prijskaart, panelen eronder), en hun perioden en vermenigvuldigers worden na elke wijziging opgeslagen in `settings.json` en hersteld whenever een kaart opent. Een beschadigde waarde valt terug op zijn standaard, en een mislukte opslag toont een kort bericht in de kaart (de kaart werkt door).
- **MACD-paneel** (taak 42): een "MACD 12/26/9" selectievakje voegt een paneel onderaan toe met een histogram (groen boven nul, rood eronder), de MACD-lijn (doorblauw) en de signaallijn (gestreept oranje), een nullijn, een legenda en `MACD / Signal / Hist` waarden in de hover-lijn. De "MACD..." knop zet de snelle, langzame en signaalperioden (2 tot 200). De indicatorbesturing staat op twee rijen onder de hover-lijn (overlays, daarna RSI en MACD), zodat het kaartvenster smal blijft, en een lange hover-lijn wrapt.
- **Bollinger Bands** (taak 41): een "Bollinger 20, 2" selectievakje op de kaart tekent drie blauwgroene lijnen (gestippeld boven en onder, doorgetrokken midden) met een licht gearceerd gebied ertussen, benoemd in de legenda; de hover-lijn voegt `BB upper / middle / lower` toe. De "Bands..." knop zet de periode (2 tot 1000) en het aantal standaardafwijkingen (0.5 tot 5).
- **RSI-paneel** (taak 40): een "RSI 14" selectievakje en een periodevak op de kaart voegen een paneel onder het volume toe met de RSI-lijn (0 tot 100), gestreepte geleiders op 30 en 70, en de waarde in de hover-lijn. Hij zoemt mee met de prijskaart.
- **Moving averages overlay** (taak 39): de candlestick-kaart heeft "SMA 20" en "EMA 50" selectievakjes (doorblauwe en gestreepte oranje lijnen, benoemd in een legenda en in de hover-lijn) en een "Moving averages..." knop om ze te wisselen en hun perioden te kiezen (presets 10, 20, 50, 100, 200, of type 2 tot 1000).
- **Gekoppelde tijdassen** (taak 19): elke kaart opent in zijn eigen venster, en met "Link time axes of open charts" aangevinkt (de standaard) doet zoomen of verplaatsen van één kaart hetzelfde in alle andere; vink het uit om ze onafhankelijk te verplaatsen. Werkt tussen candlestick- en vergelijkingskaarten.
- **Datanauwkeurigheidscontrole** (taak 22): `python -m aexapp.checks latest` print de nieuwste opgeslagen closes om naast live.euronext.com te lezen, `compare FILE --stored` vergelijkt de opgeslagen closes met Euronext-waarden die je zelf hebt ingetikt, en [data-verification.md](data-verification.md) heeft de korte checklist.
- **Berichten in gewone taal** (taak 21): update-problemen tonen een korte banner zonder technische woorden; een fout die niets anders opvangt (en een startfout) toont één kort berichtvenster dat zegt wat te doen en de logfile benoemt, terwijl de stack trace alleen naar de log gaat.
- **Software-rendering instelling** (taak 20): een selectievakje "Software-rendering (voor oude grafische drivers)" onder de watchlist laat Qt met zijn eigen CPU-renderer tekenen en zet pyqtgraph-antialiasing uit. Het wordt opgeslagen in `settings.json` en is van kracht na een herstart. `python -m aexapp --software-rendering` forceert het voor één run, voor wanneer het venster te kapot is om het selectievakje te bereiken.
- **Sparklines** (taak 14): elke watchlist-rij heeft een "Trend" kolom met een kleine lijn van de laatste drie maanden closes (groen wanneer omhoog over de periode, rood wanneer omlaag); hover voor de verandering in woorden, klik de kop om daarop te sorteren.
- **Candlestick-kaart** (taak 16): dubbelklik een rij in de watchlist om een kaartvenster te openen met candles en een volume-paneel, zoomen en pannen, en de datum, open/hoog/laag/sluit, verandering en volume van de balk onder de muis.
- **Tijdbereik-selectie** (taak 17): knoppen 1M, 3M, 6M, 1Y, 5Y en Max boven de kaart springen naar die periode (teruggeteld vanaf de nieuwste dag); de 1Y-knop is geselecteerd bij openen, en zoomen met de hand wist de selectie.
- **Aandelen vergelijken herbaseerd naar 100** (taak 18): selecteer rijen in de watchlist (Ctrl-klik of Shift-klik) en druk "Compare selected": één kaart met de AEX en de gekozen aandelen als lijnen die allemaal op 100 beginnen op dezelfde dag, met een legenda, eindlabels en dezelfde bereikknoppen.
- **Kiezen wat je followed** (taak 15): "Edit watchlist..." opent een checklist van alle instrumenten; de keuze wordt opgeslagen in `settings.json` en hersteld bij de volgende start.
