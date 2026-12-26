# Architectuur

Een persoonlijke desktopapp die dagelijkse AEX-data opslaat en grafieken maakt. De redenering achter elke keuze staat in [AEX-design-decisions.md](../../AEX-design-decisions.md); deze pagina beschrijft hoe de code er nu uitziet.

## Lagen

```
        +------------------+
        |       ui         |   PySide6 + pyqtgraph
        +--------+---------+
                 |
        +--------+---------+        +-------------------+
        |   repository     |        |    datasource     |
        |  PriceRepository |        |  DataSource (ABC) |
        |  SQLite via      |        |  YahooDataSource  |
        |  SQLAlchemy Core |        |  getypeerde fouten |
        +------------------+        +-------------------+
                 ^                           |
                 +-------- PriceRow ---------+
```

Zowel de databron als het register spreken de simpele dataklassen `Instrument` en `PriceRow` ([models.py](../../src/aexapp/repository/models.py)). Geen van beide weet van het andere.

| Package | Verantwoordelijkheid |
|---|---|
| `aexapp.datasource` | `DataSource` interface, `YahooDataSource`, fouten (`EmptyResultError`, `RateLimitedError`, `SourceUnavailableError`) |
| `aexapp.repository` | `PriceRepository`, modellen, standaard databasepad |
| `aexapp.instruments` | Laadt de instrumentenlijst uit CSV |
| `aexapp.history` | `load_history` (volledige historie) en `update_history` (alleen dagen missing sinds de laatst opgeslagen dag), beide met voortgang en een faalrapport; `python -m aexapp.history [--update]` |
| `aexapp.refresh` | `refresh()`: voert de update uit en zet elke uitkomst (inclusief een crash) om in een `RefreshResult` met een bericht in gewone taal; gooit nooit een fout |
| `aexapp.paths` | Per-gebruiker mappen en bestanden: `app_data_dir()`, `default_db_path()`, `default_log_path()`, `default_settings_path()` (`%APPDATA%\AexApp` op Windows, `~/Library/Application Support/AexApp` op macOS, `~/.local/share/AexApp` op Linux) |
| `aexapp.checks` | Dataverificatie: `check_coverage` (ontbrekende tickers, hiaten, verouderde data), `compare_closes` (tegen referentieprijzen), `latest_closes` (nieuwste opgeslagen closes per instrument, gelezen via `PriceRepository`); `python -m aexapp.checks coverage|compare [--stored]|latest` |
| `aexapp.app` | `main()` (`python -m aexapp`): logging, instellingen, rendering-modus, de startdatabase als er nog geen database is, repository, hoofdvenster; `--self-check` en `--software-rendering`. De enige plek waar de UI, de repository en de databron aan elkaar worden gekoppeld |
| `aexapp.watchlist` | `build_watchlist` (plain Python: laatste slotkoers, verandering, trend en 52-wekenbereik per instrument, gelezen via `PriceRepository`) en `list_choices` |
| `aexapp.explanations` | `Explanation`, `EXPLANATIONS` (SMA, EMA, Bollinger, RSI, MACD), `GLOSSARY`, `explanation(key)`: de gewone-taalteksten van de indicators; geen Qt |
| `aexapp.pricecontext` | `price_context(closes)`: de 52-weken hoogste, laagste en drawdown uit slotkoersen; geen Qt, geen database |
| `aexapp.chartdata` | Kaartdata zonder Qt: `Bars`, `rebase`, `range_start`, de indicatorkeuzes (`Overlays`, `BollingerSetting`, `RsiSetting`, `MacdSetting`, `IndicatorSettings`) en de lijnberekeningen bovenop `aexapp.indicators` |
| `aexapp.seed` | De vooraf gevulde startdatabase: `build_seed`, `install_seed`; `python -m aexapp.seed build` |
| `aexapp.settings` | `Settings`: key-value voorkeuren als JSON (`settings.json` in de datafolder): de watchlist, de software-renderingmodus, de indicatorkeuzes en de drempel voor verouderde data; tolereert een ontbrekend, beschadigd of onbeschrijfbaar bestand |
| `aexapp.export` | CSV-export van opgeslagen prijzen: `export_prices(repo, path, symbols)`, `write_prices_csv`, `format_number`; leest via `PriceRepository`, geen Qt |
| `aexapp.staleness` | `staleness_message(latest, today, stale_after_days)`: de waarschuwingstekst wanneer de nieuwste opgeslagen prijs te oud is, of `None`; geen Qt, geen database |
| `aexapp.logsetup` | `configure_logging()`: roterende filelog onder de `aexapp` logger, niveau uit argument of `AEXAPP_LOG_LEVEL`, logt niet-opgevangen exceptions |
| `aexapp.data` | Meegeleverde datafiles (`instruments.csv`) |
| `aexapp.indicators` | Pure functies `sma`, `ema`, `rsi`, `bollinger`, `macd` en `closes_of(rows)`: closes erin, even lange lijsten uit, `None` in de warm-up; geen Qt, geen database |
| `aexapp.ui.axis_link` | `AxisLinker`: houdt de tijdrange van geregistreerde pyqtgraph plots gelijk terwijl linking aan staat |
| `aexapp.ui.error_dialog` | `install_exception_hook(log_path)`: niet-opgevangen fouten gaan naar de log met hun trace en de gebruiker ziet één simpele `QMessageBox` die de logfile noemt; `show_error`, `error_text` |
| `aexapp.rendering` | `apply_rendering(software)`: kiest normale of software rendering voordat de `QApplication` bestaat (Qt software OpenGL, pyqtgraph `useOpenGL`/`antialias` uit); `antialiasing` flag voor widgets die hun eigen lijnen tekenen |
| `aexapp.ui` | Desktop UI. Hij krijgt callables en gewone data, dus hij importeert de database of de provider nooit: `main_window` (watchlist-tabel, banner, "data as of" regel, knoppen voor kaarten en vergelijking, vinkjes voor rendering en koppelen), `watchlist_model` (tabelmodel, numeriek sorteren, sparklines), `watchlist_dialog`, `update_dialog` (voortgangsbalk met een Annuleer-knop, de update draait in een `QThread`), `welcome_dialog` (scherm voor de eerste start), `indicator_guide` (het gidsvenster), `focus_tips` (tooltips bij toetsenbordfocus), `export_dialog` (wat te exporteren), `status_banner`, `chart_window` (candles, volume, indicator-overlays en -panelen), `compare_window` en `indicator_dialog` (instellingen van de voortschrijdende gemiddelden, Bollinger Bands en MACD) |

## Regels

1. Alle database-toegang gaat via `PriceRepository`. Geen SQL ergens anders.
2. Alleen SQLAlchemy Core, geen SQLite-specifieke features, zodat Postgres een connection-string wijziging is.
3. Een dataprovider is vervangbaar: implementeer `DataSource` en gooi alleen de getypeerde fouten, nooit library-exceptions.
4. De UI mag de database of een provider niet direct importeren.
5. Data wordt ververst bij het starten van de app, niet volgens een schema, en de app blijft offline werken met wat is opgeslagen.
6. Gebruikersbestanden (database, log, instellingen) staan in de per-gebruiker datafolder van `aexapp.paths`, nooit naast het programma, en er staat geen platformpad hard-gecodeerd.
7. De app werkt op Windows, macOS en Linux: overal `pathlib`, geen OS-specifieke code buiten `aexapp.paths` en packaging, en elke platformtak heeft een test voor elk platform.

## Database schema

`instruments`

| Kolom | Type | Notities |
|---|---|---|
| id | integer | primary key |
| symbol | text | uniek, bijvoorbeeld `ASML.AS` |
| name | text | |
| type | text | `index` of `stock` |
| currency | text | bijvoorbeeld `EUR` |

`meta`

| Kolom | Type | Notities |
|---|---|---|
| key | text | primary key; momenteel alleen `last_successful_update` |
| value | text | ISO timestamp (UTC) van de laatste volledig succesvolle update |

`prices_daily`

| Kolom | Type | Notities |
|---|---|---|
| instrument_id | integer | foreign key naar `instruments.id`, deel van de primary key |
| date | date | deel van de primary key |
| open, high, low, close, adj_close | float | |
| volume | bigint | nullable |

`PriceRepository` upsert op `(symbol, date)`: een dag opnieuw opslaan vervangt zijn waarden, en prijzen opslaan voor een symbool dat niet in `instruments` staat gooit `UnknownInstrumentError`.

## Een databron toevoegen

1. Subclass `DataSource` in `src/aexapp/datasource/`.
2. Implementeer `fetch_daily(symbol, start, end)`, die `PriceRow` objecten teruggeeft met de einddatum inclusief.
3. Vertaal elke library-fout naar de fouten in `datasource/errors.py`.
4. Test met een stubbed fetcher, zoals in `tests/test_yahoo_datasource.py`. Tests mogen geen netwerk gebruiken.

## Updaten bij app-start

`update_history` vraagt de bron van elk instrument om `[laatst opgeslagen dag, vandaag]`, niet voor de dag erna. De laatst opgeslagen dag kan zijn opgeslagen voordat de beurs sloot, dus hij wordt opnieuw opgehaald en vervangen. Lege antwoorden voor een instrument dat al data heeft bedeuten "niets nieuws" en zijn geen fouten, dus weekenden en feestdagen hebben geen speciale afhandeling nodig. Het verzoek begint eigenlijk `OVERLAP_DAYS` (7) dagen vóór de laatst opgeslagen dag: Yahoo herstelt de gecorrigeerde close van elke oudere dag na een dividend, en een split verandert oudere closes ook. `_is_restated` vergelijkt de opnieuw opgehaalde dagen vóór de laatst opgeslagen dag met de opgeslagen (relatieve tolerantie `1e-6` op close en gecorrigeerde close); bij een verschil wordt de volledige historie van het instrument opnieuw opgehaald en opgeslagen (`InstrumentResult.restated`, gelogd op INFO). De laatst opgeslagen dag is uitgesloten van de vergelijking omdat hij een onafgemaakte dag kan zijn. Een correctie ouder dan het overlap-venster wordt alleen noticed via een later verschil erbinnen; een instrument dat zijn historie wijzigt zonder de laatste week aan te raken wordt niet gedetecteerd. Voer `python -m aexapp.history` uit voor een handmatige volledige herlaad. De UI wrapt de call in `UpdateProgressDialog`, die hem op een worker-thread draait zodat het venster responsief blijft.

## Offline- en faalgedrag

`refresh()` wrapt `update_history` en laat nooit een fout als exception de UI bereiken. Uitkomsten: `OK` (opgeslagen als laatste succesvolle update), `PARTIAL` (sommige instrumenten faalden), `UNAVAILABLE` (elk instrument faalde; het bericht noemt de waarschijnlijke reden) en `ERROR` (een onverwachte exception, ook naar de log geschreven) en `CANCELLED` (de gebruiker stopte hem; zie "Eerste start en annuleren"). Na drie opeenvolgende `SourceUnavailableError`resultaten worden de resterende instrumenten overgeslagen, zodat een offline start snel is. Opgeslagen prijzen worden nooit gewijzigd door een mislukte update, dus de app opent altijd met zijn opgeslagen data.

## Logging

Roep `configure_logging()` één keer bij programma-start aan. Alle modules gebruiken `logging.getLogger(__name__)`, dus records belanden onder de `aexapp` logger en in `aexapp.log`. Regel: technische details (exception types, tracebacks, symbolen, dateranges) gaan alleen naar de log; berichten die in de UI worden getoond zijn in gewone taal en bevatten nooit exception-tekst. De databron logt mislukte verzoeken (warning) en het register logt elke exception met zijn traceback voordat hij hem opnieuw gooit.

## Watchlist en hoofdvenster

`aexapp.watchlist.build_watchlist(repo, symbols)` is plain Python: hij leest recente prijzen via `PriceRepository` en geeft één `WatchlistEntry` per instrument terug (laatste close, verandering % versus de vorige opgeslagen close, datum). Instrumenten zonder prijzen blijven in de lijst met lege waarden. `MainWindow` krijgt callables (één die entries laadt, één die de update draait, en andere voor kaartdata en voor de keuzes van watchlist, rendering en indicatoren), zodat hij de repository of provider nooit importeert. `aexapp.app.main` (`python -m aexapp`) verbindt ze: logging, instellingen en rendering-modus, de startdatabase als er nog geen database is, instrumenten, repository, `refresh`. Bij start wordt de opgeslagen data direct getoond; de update draait in het achtergrondvenster, daarna laadt de tabel opnieuw en rapporteert de banner de uitkomst. Winst en verlies worden getoond met ▲ / ▼ / ■ en een teken, kleur is alleen een hint. Sorteren gebruikt ruwe getallen en datums, met lege cellen altijd laatste. `build_watchlist` laadt per instrument `LOAD_DAYS` (400) kalenderdagen aan closes. Elke entry draagt `trend`, de closes van de laatste `LOOKBACK_DAYS` (90) kalenderdagen, oudste eerst, en het 52-wekenbereik van `aexapp.pricecontext.price_context` over alle geladen closes (zie "52-wekenbereik" hieronder). `SparklineDelegate` in `watchlist_model` tekent hem in de "Trend" kolom met `QPainter` (geen pyqtgraph, dus goedkoop voor 26 rijen); hij schaalt elke lijn naar zijn eigen minimum en maximum, tekent niets bij minder dan twee closes, en kleur is alleen een hint: de tooltip (`trend_tooltip`) en de sorteerorde dragen de richting als percentage. De verandering is gebaseerd op de closes in de database, dus op een dag waarop Yahoo geen rij heeft voor een instrument vergelijkt hij de twee nieuwste dagen die bestaan.

## Grafieken

`aexapp.chartdata.Bars` zet opgeslagen `PriceRow`s om in numpy arrays en produceert de hover-tekst (`describe`) en de nearest-bar lookup, zonder Qt. `aexapp.ui.chart_window.ChartWindow` tekent ze met pyqtgraph: een prijsplot met `CandlestickItem` en een volumeplot eronder, met gekoppelde tijdassen (een datum-as over timestamps; weekenden zijn hiaten). De hele historie wordt één keer in een `QPicture` getekend, zodat zoomen en pannen soepel blijven (ongeveer 7.300 bars voor ASML tekenen in 0.1 s). Stijgende dagen worden hol getekend en dalende dagen gevuld, zodat de richting niet alleen door kleur wordt getoond. Zoomen en pannen werken op de tijd-as; de waarde-assen schalen opnieuw naar de bars in beeld. De kaart krijgt zijn rijen van een callable die aan `MainWindow` wordt gegeven (`load_prices`), zodat de UI de repository nog steeds nooit aanraakt. De bereikknoppen gebruiken `chartdata.range_start` (kalendermaanden terug vanaf de laatst opgeslagen dag, begrensd tot de historie; "Max" is alles). Candles gebruiken de ruwe open/hoog/laag/sluit, niet de dividend-gecorrigeerde waarden. Indicatoren worden in hetzelfde venster getekend: overlays op de koersgrafiek (voortschrijdende gemiddelden, Bollinger Bands) en extra grafiekrijen onder het volume (RSI, MACD); zie de secties hieronder.

## Vergelijkingskaart

`chartdata.rebase` zet meerdere `Bars` om in lijnen die allemaal 100 zijn op de basisdag: de eerste dag, op of na de gekozen bereikstart, waarop elk instrument een opgeslagen close heeft (zodat een dag die voor één instrument ontbreekt, of een latere notering, de basisdag verplaatst in plaats van de lijnen te breken). Closes worden gebruikt zoals opgeslagen, niet gecorrigeerd voor dividenden, wat overeenkomt met de `^AEX` prijsindex. `ui.compare_window.CompareWindow` tekent de lijnen: de AEX dik, gestreept en zwart, de anderen in een kleurblind-veilige palette; elke lijn heeft een legenda-item en een label met zijn ticker aan zijn rechtereind, zodat kleur nooit de enige identificatie is. De bereikknoppen voeren `rebase` opnieuw uit, zodat de lijnen op 100 starten aan het begin van het bereik. `MainWindow` zet `^AEX` altijd als eerste (`REFERENCE_SYMBOL`) en schakelt "Compare selected" in wanneer minstens één andere rij is geselecteerd. Instrumenten zonder opgeslagen data worden genoemd in de read-out.

## Indicators

`aexapp.indicators` is plain Python (een test controleert dat importeren geen Qt laadt). Elke functie neemt closes oudste eerst (lijst of numpy array) en geeft lijsten precies even lang als de input, zodat een waarde op index `i` bij de datum op index `i` hoort; `closes_of(rows)` zet opgeslagen `PriceRow`s om in uitgelijnde `(datums, closes)`. Posities zonder genoeg historie zijn `None`. Korte of lege input geeft alle-`None` of lege lijsten, nooit een exception; alleen een periode onder 1 gooit `ValueError` (de instellingsklassen in `chartdata` begrenzen elke periode die van de gebruiker of uit het instellingenbestand komt voordat ze hier aankomt). Een missing close (`None` of `nan`) maakt alleen de waarden die ervan afhangen leeg. Conventies: EMA start met de SMA van de eerste `period` closes; RSI gebruikt Wilder's smoothing (100 voor alleen winst, 0 voor alleen verlies, 50 voor een vlakke serie); Bollinger Bands gebruiken de population standard deviation; MACD is EMA(12) − EMA(26) met een 9-periodige EMA signaal. Inputs zijn de ruwe opgeslagen close, zoals de candles, niet de dividend-gecorrigeerde close. De RSI-test controleert Wilder's textbook voorbeeld: hij geeft 70.46 waar het gepubliceerde spreadsheet 70.53 toont, omdat het spreadsheet zijn averages afrondt.

## Moving average overlays

`aexapp.chartdata.Overlays` (frozen dataclass: SMA aan/uit en periode, EMA aan/uit en periode; perioden worden begrensd tot 2..1000 in `__post_init__`) is de hele state. `overlay_lines(bars, overlays)` berekent de ingeschakelde averages via `aexapp.indicators` over de *hele* historie, één keer per wijziging, zodat de waarden aan de linkerrand van elke zoom al warm zijn en zoomen of de bereikknoppen geen herberekening nodig hebben; warm-up posities zijn `nan`. `ChartWindow.set_overlays` verwijdert de oude lijn-items, tekent één `PlotDataItem` per average (`connect="finite"`, zodat de `nan`-gap aan het begin niet wordt getekend), vult de legenda (`price_plot.addLegend`, verborgen zolang niets aan staat), past de waarde-as aan op de zichtbare candles *en* average waarden, en ververst de hover-tekst (`describe_overlays`). SMA is een doorblauwe lijn, EMA een gestreepte oranje, zodat ze verschillen in stijl en label naast kleur. `OverlayDialog` (`aexapp.ui.indicator_dialog`) bevat de tick boxes en bewerkbare preset periode boxes en geeft een nieuwe `Overlays` terug; een leeg periodeveld behoudt de oude periode. Waarden komen alleen van opgeslagen closes, nooit van het netwerk. Hetzelfde patroon (state dataclass, pure lijnberekening, venster tekent) wordt gebruikt voor RSI (hieronder) en is bedoeld voor Bollinger en MACD (taken 41 en 42).

## RSI-paneel

`aexapp.chartdata.RsiSetting(on, period)` is de state (periode begrensd tot 2..100 in `__post_init__`); `rsi_line(bars, period)` berekent `indicators.rsi` over de hele historie vanuit opgeslagen closes (`nan` tijdens warm-up, waarden 0..100) en `describe_rsi` geeft de hover-tekst. `ChartWindow` bouwt altijd een derde plotrij (`rsi_plot`, x-gekoppeld aan de prijsplot met `setXLink`) maar houdt hem verborgen tot `set_rsi` hem toont, zodat zoomen of pannen van beide panelen beide beweegt, en `time_plot` is nog steeds de prijsplot, zodat de cross-window `AxisLinker` de RSI ook aanstuurt. De y-range is vast op 0..100 met ticks op 0, 30, 50, 70, 100 en gestreepte `InfiniteLine` geleiders op 30 en 70. De tijdlabels staan op het onderste zichtbare paneel (volume terwijl RSI uit staat, RSI wanneer aan).

## Bollinger Bands

`BollingerSetting(on, period, deviations)` (periode begrensd tot 2..1000, deviations tot 0.5..5, nan valt terug op 2) is de state; `bollinger_lines(bars, setting)` geeft `upper`, `middle` (de SMA) en `lower` terug vanuit `indicators.bollinger` over de hele historie; `describe_bollinger` geeft de hover-tekst. `ChartWindow.set_bollinger` tekent drie `PlotDataItem`s op de prijsplot, beginnend op de eerste geldige dag, en een `FillBetweenItem` tussen upper en lower. De curven hebben `setClipToView(False)` nodig: de plot clipt curven naar de view, en de fill wordt één keer gebouwd vanuit de curve data, dus geclipte curven zouden alleen het deel arcsieren dat zichtbaar was toen de bands werden getekend. Alleen de middenlijn is benoemd, zodat de legenda één entry heeft (`Bollinger 20, 2`); een item uit de plot verwijderen verwijdert zijn legenda-entry, dus averages en bands verstoren elkaar niet. De waarde-as past ook de bands aan. `BollingerDialog` heeft het tick box, het periode box en een spin box voor de deviations. De verborgen RSI-rij reserveert geen hoogte (`_reserve_rsi_row`: stretch 0 en maximum height 0); anders laten de plots een lege strip onderaan over.

## MACD-paneel

`MacdSetting(on, fast, slow, signal)` is de state: elke periode wordt begrensd tot 2..200 en fast/slow worden in orde gebracht (gelijke waarden worden uit elkaar getrokken), zodat de langzame EMA altijd langzamer is. `macd_lines(bars, setting)` geeft `macd`, `signal` en `histogram` terug vanuit `indicators.macd` over de hele historie (`nan` in warm-up) en `describe_macd` geeft de hover-tekst. `ChartWindow` bouwt een vierde plotrij (`macd_plot`, x-gekoppeld aan de prijsplot, verborgen tot getoond) met een `BarGraphItem` histogram met per-bar brushes (groen op of boven nul, rood eronder), de MACD-lijn, de gestreepte signaallijn, een nul `InfiniteLine` en zijn eigen legenda (`macd_legend`). Zijn waarde-as past de zichtbare waarden en nul aan (`_fit_y`). `_arrange_panels` vervangt de RSI-only logica: hij toont de gekozen sub-panelen, geeft verborgen ones stretch 0 en maximum height 0 (geen lege strip), en zet de datumlabels onder het onderste zichtbare paneel (volume, RSI of MACD). `MacdDialog` heeft een tick box en drie spin boxes. De indicatorbesturing is verplaatst naar twee extra rijen (overlays: SMA, EMA, Bollinger; panelen: RSI, MACD) en het hover label negeert zijn tekstbreedte en wrapt, omdat met elke besturing op één rij de minimum vensterbreedte boven 1800 pixels groeide, te breed voor een klein scherm; een test houdt het venster binnen 1000 pixels. De twee rijen zijn `FlowLayout`s (`aexapp.ui.flow_layout`, een layout die als tekst afbreekt): hun minimumbreedte is die van de breedste besturingsgroep, dus een breed lettertype of schermschaling (de Windows-testrun had meer dan 1000 pixels nodig met één rij per soort) breekt de besturing over meer regels af in plaats van het venster te verbreden.

## Gekoppelde tijdassen

Grafieken zijn aparte top-level vensters (geen docks), geopend vanuit de watchlist en bijgehouden in `MainWindow.charts`. Elk kaartvenster stelt `time_plot` beschikbaar (de plot met de tijd-as; `None` voor een kaart zonder data). `MainWindow` beheert één `AxisLinker` en registreert de `time_plot` van elke kaart wanneer hij opent, en verwijdert hem wanneer het venster wordt vernietigd. De linker luistert naar de `sigXRangeChanged` van elke plot en roept `setXRange` aan op de anderen, met een re-entrancy flag zodat de echo wordt genegeerd. Alleen de tijdrange wordt gedeeld; elke plot past nog steeds zijn eigen waarde-as aan, en een range die door linking wordt gezet wist de bereikknoppen zoals een handmatige zoom dat doet. Linking staat standaard aan, het selectievakje "Link time axes of open charts" roept `set_enabled` aan. Switching on lijnt elke kaart uit met de plot die als laatste bewoog, en een kaart die opent terwijl linking aan staat neemt de huidige range over. Een plot waarvan het C++ object al weg is wordt zonder fout gedropt. De keuze wordt niet bewaard tussen runs. Docks binnen één venster zouden een ander layout zijn; de backlog accepteert "windows or docks".

## Berichten en fouten

Regel: de UI toont nooit een exception naam, een bericht van een library of een stack trace; die gaan naar de log (`aexapp.log`, zie `aexapp.logsetup`). Verwachte fouten worden omgevormd tot simpele zinnen waar ze ontstaan: `refresh` mapt elke uitkomst naar een `RefreshResult.message` (getoond in de banner), en de settings en watchlist saves zeggen "could not be saved" in het venster. Voor alles anders roept `aexapp.app.main` `install_exception_hook(log_path)` aan direct na het creëren van de `QApplication`. Hij vervangt `sys.excepthook` (die van `logsetup`, die ook de trace naar stderr print): de trace wordt gelogd op CRITICAL en één berichtvenster zegt "Something went wrong..." met het pad van de logfile. Zolang een box open is, worden verdere fouten alleen gelogd, zodat een herhalende fout geen dialogs kan stapelen. Fouten in andere threads worden alleen gelogd, omdat widgets alleen vanuit de hoofdthread mogen worden aangeraakt (de update thread vangt zijn eigen fouten al op). Als het venster niet kan worden gebouwd (bijvoorbeeld een vergrendelde of beschadigde database), logt `main` het, toont "The app could not start..." en geeft 1 terug. `tests/test_messages.py` controleert dat geen faalsoort technische tekst in een bericht zet.

## Rendering modus

Qt legt zijn graphics backend vast wanneer de `QApplication` wordt gecreëerd, dus `aexapp.app.main` leest `Settings.software_rendering` (standaard `False`, alleen bool; al het andere wordt genegeerd met een warning) en roept `aexapp.rendering.apply_rendering` als eerste aan. Software modus zet `Qt.AA_UseSoftwareOpenGL` en `pyqtgraph.setConfigOptions(useOpenGL=False, antialias=False)`; normale modus zet pyqtgraph `antialias=True` en laat Qt's backend-keuze alleen. pyqtgraph's eigen standaard is al geen OpenGL, dus het deel dat helpt bij kapotte drivers is Qt's software OpenGL. `rendering.antialiasing` wordt gelezen door de sparkline delegate. Het selectievakje in `MainWindow` (`RenderingChoice`: current en save callables) slaat alleen de keuze op en toont "Restart the app for this to take effect."; een mislukte opslag wordt op dezelfde plek gezegd. De flag `--software-rendering` forceert de modus voor één run zonder op te slaan. Dit is ongeverifieerd op de echte doel-PC (taak 1): het moet op de legacy machine worden geprobeerd.

## De watchlist kiezen

`MainWindow` krijgt een `WatchlistChoice` (drie callables: alle instrumenten, de opgeslagen selectie, save). De "Edit watchlist..." knop opent `WatchlistDialog`, een checklist van elk instrument (index eerst, dan op naam; alles aangevinkt wanneer de gebruiker nooit heeft gekozen). OK slaat de aangevinkte symbolen in die orde op via `Settings.set_watchlist` en laadt de tabel opnieuw; Cancel verandert niets. `None` (nooit gekozen) toont alles, een lege lijst toont een uitleg. Een mislukte opslag wordt in de banner gerapporteerd en de keuze geldt nog tot de app sluit. Compare neemt nog steeds altijd de AEX mee, ongeacht of hij op de watchlist staat.

## Packaging

`packaging/aexapp.spec` bouwt de one-folder app vanuit `packaging/launch.py`; `scripts/build.py` voert het uit en daarna `AexApp --self-check`. `.github/workflows/build.yml` doet dit op een Windows runner. Details in [building.md](building.md).

`packaging/installer.iss` (Inno Setup) wrapt `dist/AexApp/` in `dist/installer/AexApp-Setup-<versie>.exe`: per-gebruiker install (geen administrator), vaste `AppId` zodat een nieuwere setup ter plaatse upgrade, Start menu-snelkoppeling, optionele desktop-snelkoppeling. Het installatieprogramma schrijft nooit naar de per-gebruiker datafolder, en zijn uninstall code biedt aan `%APPDATA%\AexApp` te verwijderen met het antwoord standaard op No (nooit voor een silent uninstall). Een test koppelt de `DataFolder` van het script aan `aexapp.paths.APP_DIR_NAME`. `scripts/build_installer.py` vindt `ISCC.exe` en compileert met `/DAppVersion=<aexapp.__version__>`; `scripts/test_installer.py` installeert, upgradet en uninstallt silently op Windows en controleert dat de data overleeft. Beide eindigen met 2 op andere systemen.

## Prefilled database

`aexapp.seed` maakt en installeert een startdatabase. `build_seed(out, source, instruments)` schrijft een vers SQLite bestand via `PriceRepository` en `load_history` (de CLI is `python -m aexapp.seed build`, die het resultaat verwijdert als elk instrument faalde). `packaging/aexapp.spec` voegt `packaging/seed/prices.db` toe als `seed/prices.db` wanneer het bestaat. `install_seed(db_path)` draait in `app.main` voordat de repository wordt geopend: hij doet niets tenzij de frozen app een seed heeft (`seed_path()` is `None` in een checkout) **en er geen databasebestand bestaat**, kopieert de seed naar `prices.db.seed-tmp`, opent die kopie met `PriceRepository` om zeker te zijn dat hij prijzen bevat, en `os.replace`t hem op zijn plek. Hij gooit nooit een fout; elke mislukking wordt gelogd en de app start leeg zoals voorheen, zodat regel 5 (refresh bij start, offline werken) ongewijzigd is en er geen SQL buiten het register staat. De self-check voert dezelfde installatie uit op een tijdelijk pad wanneer de build een seed bevat. Het installatieprogramma heeft geen extra code nodig: de seed is deel van de one-folder output die hij wrapt, en de datafolder van de gebruiker wordt nog steeds nooit overschreven.

## Eerste start en annuleren

Een start zonder opgeslagen prijzen (`MainWindow.has_no_data()`: de watchlist heeft rijen en geen enkele heeft een datum) is een eerste start, bijvoorbeeld wanneer de app uit een checkout draait of het installatieprogramma geen seed meebracht. Met `show_welcome` aan (gezet door `aexapp.app`) toont `MainWindow.start()` eerst `WelcomeDialog`: wat de app doet, dat de volledige historie van Yahoo Finance komt, dat het netwerk en een paar minuten nodig zijn, en dat het gestopt kan worden. "Download history" roept `run_update(initial=True)` aan; "Not now" downloadt niets en laat de knop "Update now" staan, die `run_update()` aanroept en ook de nieuwe poging is na een stop of een mislukking. `UpdateProgressDialog` toont "Downloading <symbol> (k of n)" per instrument en heeft een Annuleer-knop.

Annuleren is coöperatief. Een `UpdateTask` wordt aangeroepen als `task(progress, cancel)`, waar `cancel()` waar is zodra Annuleer is ingedrukt (een `threading.Event` in `UpdateWorker`). `refresh(..., cancel=...)` geeft hem door aan `update_history` / `load_history`, die hem vóór elk instrument vragen, dus het instrument dat bezig is wordt afgemaakt en zijn prijzen worden opgeslagen. De `LoadReport` heeft dan `cancelled=True`, `refresh` geeft `Status.CANCELLED` terug met een bericht dat zegt hoe ver het kwam en hoe je verdergaat, en de run wordt niet vastgelegd als succesvolle update. Voor de nieuwe poging wordt niets bijgehouden: een instrument zonder prijzen krijgt altijd zijn volledige historie, dus de volgende update (de knop, of de volgende start) gaat verder waar de stop eindigde. Niets in het dialoogvenster of het venster kent de database of de provider.

## 52-wekenbereik

`aexapp.pricecontext.price_context(closes)` geeft de 52-weken `high`, `low` en `drawdown_pct` van een lijst closes terug, of `None`. Een jaar zijn de laatste `TRADING_DAYS_52W` (252) opgeslagen closes, niet 365 kalenderdagen, zodat feestdagen en gaten het niet verkorten; een aandeel met minder historie krijgt een bereik over wat het heeft. Het bereik gebruikt slotkoersen, net als de laatste close en de dagverandering ernaast, dus een aandeel dat op een nieuw hoogtepunt sluit heeft een drawdown van precies nul; intradag hoogste en laagste koersen worden niet gebruikt. De drawdown is `(high - last close) / high * 100`, nooit negatief. Met minder dan twee closes, of een high die niet boven nul ligt, is er geen bereik en tonen de cellen een streepje. `WatchlistEntry` draagt `high_52w`, `low_52w` en `drawdown_pct`, en de tabel heeft de kolommen "52w high", "52w low" en "Drawdown" tussen "Trend" en "Date". De drawdown wordt getoond als negatief percentage (`-12.34%`, `0.00%` op het hoogtepunt); hij sorteert op afstand, het dichtst bij zijn hoogtepunt eerst, met lege cellen laatst. De kop en de drawdown-cel hebben tooltips die zeggen wat de getallen betekenen en de periode. Alles komt uit opgeslagen prijzen, dus het werkt offline en volgt elke herlaad na een update.

## CSV-export

`aexapp.export` schrijft opgeslagen prijzen naar een bestand dat je in een spreadsheet kunt openen. Het formaat ligt vast en staat in de module beschreven: kolommen `symbol;date;open;high;low;close;adj_close;volume`, een puntkomma tussen cellen en een decimale komma (Europese spreadsheets lezen het direct), datums als ISO `YYYY-MM-DD` (geen enkele taalinstelling leest ze verkeerd), UTF-8 met een byte order mark (Excel op Windows), CRLF-regeleinden, één rij per instrument en dag, een lege cel voor een ontbrekend volume (indices). Prijzen houden tot zes decimalen zonder afsluitende nullen. `write_prices_csv(rows, path)` schrijft naar `<naam>.tmp` naast het doel en vervangt het doel pas als het bestand compleet is, zodat een mislukking (schijf vol, geen toestemming, ontbrekende map) een `OSError` geeft en nooit een kapot bestand achterlaat of een oudere export vernietigt. `export_prices(repo, path, symbols)` leest via `PriceRepository.get_prices` (alle instrumenten wanneer `symbols` `None` is), geeft het aantal rijen terug en maakt geen bestand als er geen zijn. Het werkt alleen op opgeslagen data, dus het werkt offline.

`MainWindow` krijgt een `ExportChoice` met één callable, `export(path, symbols)`, zodat hij de repository nooit importeert (`aexapp.app` koppelt `export_prices`). "Export CSV..." opent `ExportDialog` (alle instrumenten, of alleen de geselecteerde rijen als die er zijn), daarna een opslagdialoog die `aex-prices-<datum>.csv` in de thuismap voorstelt. De uitkomst, of een gewone uitleg wanneer het bestand niet geschreven kon worden of er niets is opgeslagen, verschijnt in een regel onder de tabel.

## Waarschuwing voor verouderde data

Een geslaagde update bewijst niet dat de prijzen actueel zijn: de bron had misschien niets nieuwers, of de app kon een tijd niet updaten. `aexapp.staleness.staleness_message` vergelijkt de nieuwste opgeslagen dag met vandaag: is die meer dan `stale_after_days` kalenderdagen oud (standaard 3, dus de slotkoers van vrijdag is maandag nog goed) dan geeft hij "Prices may be out of date: the newest stored price is from <date> (<n> days ago). Check your internet connection, then press "Update now"." terug, anders `None`; met niets opgeslagen geeft hij ook `None`, omdat het eerste-startscherm dat al afdekt. De tekst begint nooit met "Data source unavailable", dat een mislukte update beschrijft. `MainWindow.show_staleness()` zet hem na elke update in de banner en bij de start wanneer er geen updatetaak is, maar alleen als de banner leeg is: een updatebericht noemt de laatste datum al, en de waarschuwing verschijnt niet voordat de update de kans kreeg nieuwere prijzen te brengen. Het venster krijgt `stale_after_days` en `today` als callables (de app geeft `Settings.stale_after_days` mee), zodat tests en demo's beide beheersen. De drempel is de sleutel `stale_after_days` in `settings.json`; een ontbrekende, niet-gehele, booleaanse of negatieve waarde geeft de standaardwaarde met een logregel, en er is nog geen dialoogvenster voor.

## Settings

`Settings` leest `settings.json` één keer bij start en schrijft het na elke wijziging, met een tijdelijk bestand en een atomaire replace zodat een crash geen half-geschreven bestand kan achterlaten. Hij gooit nooit een fout vanwege het bestand: een ontbrekend bestand geeft de defaults; een beschadigd (bad JSON, geen object, niet UTF-8) wordt verplaatst naar `settings.json.corrupt` en gelogd; een mislukte opslag wordt gelogd en `set()` geeft `False` terug. `watchlist` is `None` tot de gebruiker een keuze maakt, wat verschilt van een lege lijst (de gebruiker koos om niets te followed). De UI leest en schrijft de watchlist-selectie, de renderingmodus en de indicatorkeuzes alleen via deze klasse.

## Uitleg bij de indicators

`aexapp.explanations` bevat de gewone-taalteksten als data: per indicator een `Explanation` met een `tip` (een tot vier zinnen, voor de tooltip) en drie langere delen voor de gids ("What it shows", "How to read it", "Keep in mind"), plus een `GLOSSARY` voor de weinige woorden die niet te vermijden zijn (closing price, trading day, average, trend, overbought, oversold) en een `REMINDER` dat een indicator een samenvatting van eerdere prijzen is en geen advies. De teksten vermijden vakjargon (de tests controleren een lijst woorden zoals `standard deviation`, `oscillator` en `volatility`), en ze beloven nooit een aantal dagen, omdat de perioden aangepast kunnen worden: ze spreken van "the number in the name". De tests controleren ook dat de moeilijke woorden die gebruikt worden in de woordenlijst staan. Niets hier hangt van Qt af, dus de teksten kunnen bekeken en vertaald worden zonder de UI aan te raken.

`ChartWindow._explain_controls` geeft elk indicator-selectievakje zijn `tip` als tooltip en als toegankelijke beschrijving (een schermlezer leest hem voor wanneer de besturing focus krijgt), en de knoppen en het RSI-periodevak een korte eigen tooltip (`_BUTTON_TIPS`). Qt toont tooltips alleen voor de muis, dus `ui.focus_tips.FocusTips` is een eventfilter dat de tooltip naast een besturing toont wanneer die focus krijgt van het toetsenbord (Tab, Shift-Tab of een sneltoets), en hem verbergt wanneer de focus weggaat; focus door een muisklik blijft met rust omdat hoveren de tip al toont. De knop "Indicator guide...", in de rij die altijd in beeld is, opent `IndicatorGuide`: een scrolbare `QTextBrowser` (hij neemt focus, dus hij kan met het toetsenbord gescrold worden) die door `guide_html()` uit dezelfde data wordt gebouwd, zodat tooltip en gids elkaar niet kunnen tegenspreken. Een kaart zonder prijzen biedt de gids ook aan.

## Weggevouwen geavanceerde besturing

De kaart houdt zijn eerste indruk eenvoudig: boven de kaart staat één rij met de voortschrijdende gemiddelden ("SMA 20", "EMA 50", "Moving averages...") en een knop "Advanced". De besturing voor Bollinger Bands, RSI en MACD zit in `ChartWindow.advanced_box`, twee rijen (bands; RSI- en MACD-panelen) in een widget die verborgen is tot de knop wordt ingedrukt; elke rij is een `FlowLayout` zoals voorheen, dus hij breekt nog steeds af bij een smal venster of een breed lettertype. Wegvouwen verbergt alleen besturing: een indicator die aan staat blijft getekend, en terwijl de sectie weggevouwen is noemt de knop wat aan staat (`Advanced (RSI, MACD on) ▸`), zodat de toestand in woorden staat en er niets getekend wordt zonder een spoor waarom. De pijl (▸ weggevouwen, ▾ open) en de woorden dragen de toestand, niet alleen het uiterlijk van de knop; het is een gewone aanvinkbare knop, dus bereikbaar met Tab en Spatie. `set_advanced_open(open)` zet hem en bewaart de keuze zoals elke indicatorkeuze; `IndicatorSettings.advanced_open` wordt opgeslagen als de sleutel `advanced_open` en tolerant gelezen (alleen een echte boolean opent hem, een ontbrekende sleutel betekent weggevouwen), en de keuze wordt met de andere indicators hersteld. Hij is globaal, net als zij: elke kaart komt op zoals de vorige is achtergelaten. De standaard voor een nieuwe gebruiker is weggevouwen. Een venster zonder prijzen houdt een werkende knop; de indicatorbesturing blijft uitgeschakeld.

## Opgeslagen indicatorkeuzes

`aexapp.chartdata.IndicatorSettings(overlays, bollinger, rsi, macd, advanced_open)` groepeert elke kaartkeuze. `to_dict()` geeft de opgeslagen vorm onder de key `indicators` in `settings.json`: `overlays` (`sma`, `ema`, `bollinger`, elk met `on` en zijn parameters) en `panels` (`rsi`, `macd`), zodat prijskaart-overlays en sub-panelen apart worden gehouden. `from_dict(data)` leest het tolerant: alles wat geen dictionary is, een ontbrekende key, een non-boolean flag, een non-getal of een nan/inf geeft dat veld zijn default en de andere velden worden behouden; getallen buiten bereik worden begrensd door de `__post_init__` van de setting classes, zodat hand-geëditte waarden nooit `aexapp.indicators` bereiken. `Settings.indicators` / `set_indicators` zijn generiek (een dict erin, een dict eruit, een non-dict wordt genegeerd met een log regel); de betekenis leeft in `chartdata`. De keuze is globaal, niet per instrument.

`ChartWindow` krijgt een `IndicatorStore(load, save)` (twee callables, zoals de watchlist en rendering keuzes), die `MainWindow` doorgeeft en `app._build_window` bouwt op `Settings`. Bij openen past `_restore_indicators` de opgeslagen keuze toe met `_restoring` gezet, zodat restaureren niets schrijft; daarna roept elke `set_overlays`, `set_bollinger`, `set_rsi` en `set_macd` `_persist` aan. Een opslag die `False` teruggeeft of een exception gooit toont `save_notice` ("Your indicator choices could not be saved ... The chart still works.") en de volgende goede opslag verbergt hem; een load die een exception gooit wordt gelogd en de defaults gelden. De vensters volgen elkaar niet: een kaart die later opent leest het bestand, een open kaart houdt wat hij heeft. Zonder een store is de keuze per venster.
