# Dataverificatie

Hoe we weten dat de instrumentenlijst en de Yahoo-prijzen vertrouwd kunnen worden (taak 2). Voer de checks opnieuw uit whenever de indexsamenstelling verandert, een ticker wordt toegevoegd, of prijzen er fout uitzien.

## 1. Welke aandelen in de AEX, AMX en AMS Next 20 zitten

De meegeleverde lijst is [src/aexapp/data/instruments.csv](../../src/aexapp/data/instruments.csv): de AEX, AMX en AMS Next 20 met hun aandelen, en de DAX (zie sectie 4); de andere Europese indexen staan in sectie 5, de Amerikaanse en wereldindices in sectie 6.

| Index (ticker) | Aandelen | Bron en datum |
|---|---|---|
| AEX (`^AEX`) | 30 | Samenstelling op [Euronext](https://live.euronext.com/en/product/indices/NL0000000107-XAMS), gedateerd 30 december 2026 |
| AMX (`^AMX`) | 25 | [Euronext](https://live.euronext.com/en/product/indices/NL0000249274-XAMS), gedateerd 17 december 2026, met de wijziging van 21 december (Wereldhave erin, Randstad naar de AEX) |
| AMS Next 20 (`ASCX.AS`) | 20 | [Euronext](https://live.euronext.com/en/product/indices/NL0000249142-XAMS), gedateerd 28 december 2026 |

De lijsten zijn op 30 december 2026 gelezen uit de kopie die een zoekmachine van de Euronext-pagina's had, omdat de pagina's hun tabellen met een script laden. Ze zijn **niet** met eigen ogen op live.euronext.com gecontroleerd. De herweging van december is gelezen uit een [persbericht van Euronext in een nieuwsbron](https://www.marketscreener.com/news/euronext-n-announces-december-2026-quarterly-review-results-of-the-aex-family-ce7850dadd8dff2d).

De AScX bestaat niet meer: in september 2025 werd het de AMS Next 20, met 20 aandelen, en ging de AEX van 25 naar 30. Euronext herziet de indexen elk kwartaal, dus vergelijk de drie pagina's in maart, juni, september en december met de lijst.

Sommige aandelen staan in de lijst op de beurs waar Yahoo's historie volledig en actueel is, niet op Amsterdam: Air France-KLM (`AF.PA`), Fagron (`FAGR.BR`), Vastned (`VASTB.BR`) en WDP (`WDP.BR`). Alle noteren in euro's.

## 2. Heeft Yahoo elke ticker

```bash
.venv/bin/python -m aexapp.checks coverage            # laatste 5 jaar
.venv/bin/python -m aexapp.checks coverage --years 10
```

Het commando vraagt Yahoo om elk instrument en print een tabel (rijen, eerste en laatste dag, missing dagen), en dan een lijst van missing of foute tickers. De exit code is 1 wanneer elke ticker niets teruggeeft.

Resultaat van de run op 2026-12-24 (5 jaar, 2021-12-25 tot 2026-12-24):

- Alle 26 instrumenten (`^AEX` en 25 aandelen, allemaal `.AS`) geven prijzen terug. **Missing of foute tickers: geen.**
- De meeste aandelen hebben 1.278 dagen. Kortere histories zijn echte noteringsdatums, geen hiaten: DSM-Firmenich vanaf 2023-04-18, Exor vanaf 2022-08-12.
- **Eén Yahoo hiaat:** `^AEX` heeft geen rij voor 2026-12-22 hoewel elk aandeel handelde. De index serie eindigt op 2026-12-21 terwijl de aandelen eindigen op 2026-12-22.
- De nieuwste handelsdag (2026-12-23) was nog niet in Yahoo voor elk instrument toen de check draaide. Behandel de nieuwste dag als voorlopig (zie het update-gedrag in [architecture.md](architecture.md)).

De hiaat-check behandelt een dag als een handelsdag wanneer minstens de helft van de instrumenten een prijs heeft, zodat een hiaat in de index zelf naar voren komt.

Resultaat van de run op 2026-12-30 met alle 119 instrumenten (5 jaar): **ontbrekende of verkeerde tickers: geen.** Noteringen die jonger zijn dan vijf jaar hebben een kortere historie (bijvoorbeeld CSG vanaf 2026-01-23 en Triodos Bank vanaf 2025-06-18). Het enige gat is `^AMX` op 2025-10-03.

## 3. Kloppen de prijzen: spot-check tegen Euronext

**Checklist** (ongeveer 10 minuten, doe het na de eerste volledige load en opnieuw wanneer prijzen er fout uitzien):

1. Start de app één keer zodat de data up-to-date is, en sluit hem.
2. Print wat er is opgeslagen: `.venv/bin/python -m aexapp.checks latest` (voeg `--days 10` toe, of `--symbols ^AEX ASML.AS` om het tevernauwen). Het listeert de nieuwste closes per instrument uit de eigen database van de app.
3. Open live.euronext.com (link hieronder) en lees de slotkoersen van minstens 5 handelsdagen voor de index en 2 of 3 aandelen. Sla de nieuwste dag over: die kan voorlopig zijn.
4. Tik die waarden in een CSV (formaat hieronder) en voer `.venv/bin/python -m aexapp.checks compare my-euronext-closes.csv --stored` uit.
5. Schrijf het resultaat in de tabel aan het eind van deze sectie. Een verschil van 0.005 of minder is een match; alles groter, of `NO PRICE`, gaat in de taak of backlog als een dataprobleem.

`--stored` vergelijkt wat de app vasthoudt, wat jij op het scherm ziet. Zonder het, haalt `compare` verse waarden op van Yahoo in plaats daarvan, wat je vertelt of Yahoo zelf klopt maar niet of onze database dat doet.

Deze stap heeft jou nodig, omdat Euronext's prijsdata niet beschikbaar is voor onze code: de historische prijzen op live.euronext.com worden door de pagina zelf geladen en de volledige datafeed is voor gelicenseerde clients. We scrapen het niet. In plaats daarvan:

1. Open de AEX pagina op [live.euronext.com](https://live.euronext.com/en/product/indices/NL0000000107-XAMS) en gebruik zijn **Historical data** download (of lees de slotkoersen uit de tabel) voor de index en, als je wilt, een paar aandelen.
2. Kies minstens 5 handelsdagen. Schrijf ze naar een CSV met deze header (een template staat in [scripts/examples/euronext_reference_template.csv](../../scripts/examples/euronext_reference_template.csv)):

   ```csv
   symbol,date,close
   ^AEX,2026-12-18,1116.69
   ASML.AS,2026-12-18,1322.60
   ```

   Gebruik ISO datums (`YYYY-MM-DD`). Een decimale komma werkt ook (`"1116,69"` tussen aanhalingstekens).
3. Voer de vergelijking uit:

   ```bash
   .venv/bin/python -m aexapp.checks compare my-euronext-closes.csv --stored   # onze database
   .venv/bin/python -m aexapp.checks compare my-euronext-closes.csv            # vers van Yahoo
   ```

   Hij print `ok`, `DIFFERENT` of `NO PRICE` voor elk, met het verschil. Prijzen matchen wanneer ze maximaal 0.005 verschillen (`--tolerance` wijzigt dit). De exit code is 1 als enige waarde verschilt.

De vergelijkingslogica zelf is getest, en je kunt zien hoe de output eruitziet zonder Euronext data:

```bash
.venv/bin/python scripts/examples/compare_demo.py
```

Die demo gebruikt onze eigen closes als stand-in referentie, dus zijn waarden zijn **niet** van Euronext.

Leg de uitkomst van je spot-check hier vast wanneer klaar:

| Datum gecontroleerd | Symbolen | Dagen vergeleken | Resultaat |
|---|---|---|---|
| _nog niet gedaan_ | | | |

Verwachte oorzaken van kleine verschillen: Yahoo's index close kan een paar seconden eerder of later worden genomen dan Euronext's officiële close, en aandelencloses kunnen verschillen wanneer Yahoo after-auction trades meerekent. Grote verschillen, of een reeks dagen met `NO PRICE`, wijzen op een echt dataprobleem en moeten in de taak worden genoteerd.

## 4. De DAX

De lijst bevat de index `^GDAXI` plus 40 aandelen met Xetra-tickers (`.DE`). De namen komen uit het Duitse Wikipedia-artikel "DAX" (tabel van november 2026). De laatste wijziging die het toont, Hochtief die Porsche Automobil Holding vervangt op 22 juni 2026, klopt met [een nieuwsbericht](https://berlinherald.com/hochtief-enters-dax-on-june-22-ousting-porsche-automobil-holding/), en STOXX kondigde [geen DAX-wijzigingen in september 2026](https://stoxx.com/stoxx-announces-scheduled-adjustments-to-dax-blue-chip-indices-sep-3-2026/) aan. Hij is **niet** vergeleken met een officiële lijst van STOXX of Deutsche Börse.

Dekkingsrun op 2026-12-30 (5 jaar), voordat de andere indexen erbij kwamen: alle 67 instrumenten geven koersen, zonder ontbrekende dagen. De nieuwste dag in Yahoo was voor elk instrument 2026-12-28.

Spot-check van de index op 2026-12-30 tegen [finanzen.net](https://www.finanzen.net/index/dax/historisch), een Duitse bron. Alle negen slotkoersen kloppen:

| Datum | Slotkoers Yahoo en finanzen.net |
|---|---|
| 2026-12-14 | 25358.32 |
| 2026-12-15 | 25141.77 |
| 2026-12-16 | 24823.37 |
| 2026-12-17 | 25175.51 |
| 2026-12-18 | 25464.88 |
| 2026-12-21 | 25786.97 |
| 2026-12-22 | 25939.93 |
| 2026-12-23 | 26305.62 |
| 2026-12-28 | 26454.58 |

De pagina weigert geautomatiseerde verzoeken, dus de waarden zijn gelezen uit de samenvatting van een zoekmachine; open de pagina om ze te bevestigen. [boerse.de](https://www.boerse.de/historische-kurse/Dax/DE0008469008) toont andere cijfers voor dezelfde dagen (26485 op 2026-12-28), waarschijnlijk uit een andere koersfeed. De DAX-aandelen zijn niet gecontroleerd.

## 5. De andere Europese indexen

De aandelen komen uit Wikipedia, gelezen op 30 december 2026. Deze lijsten zijn **niet** officieel en zijn **niet** met de indexaanbieders vergeleken. De datum is wanneer het artikel het laatst is gewijzigd, en dat is niet altijd wanneer de lijst het laatst is gecontroleerd; de oudste lopen het waarschijnlijkst achter.

| Index (ticker) | Aandelen | Wikipedia-artikel | Gewijzigd op |
|---|---|---|---|
| MDAX (`^MDAXI`) | 50 | [MDAX](https://de.wikipedia.org/wiki/MDAX) (Duits) | 7 november 2026 |
| SDAX (`^SDAXI`) | 70 | [SDAX](https://de.wikipedia.org/wiki/SDAX) (Duits) | 7 november 2026 |
| TecDAX (`^TECDAX`) | 30 | [TecDAX](https://de.wikipedia.org/wiki/TecDAX) (Duits) | 7 november 2026 |
| BEL 20 (`^BFX`) | 20 | [BEL 20](https://en.wikipedia.org/wiki/BEL_20) | 18 oktober 2026 |
| CAC 40 (`^FCHI`) | 40 | [CAC 40](https://en.wikipedia.org/wiki/CAC_40) | 28 december 2026 |
| Euro Stoxx 50 (`^STOXX50E`) | 50 | [EURO STOXX 50](https://en.wikipedia.org/wiki/EURO_STOXX_50) | 28 december 2026 |
| Stoxx 600 (`^STOXX`) | 600 | [STOXX Europe 600](https://en.wikipedia.org/wiki/STOXX_Europe_600) | 26 december 2026 |
| IBEX 35 (`^IBEX`) | 35 | [IBEX 35](https://en.wikipedia.org/wiki/IBEX_35) | 12 augustus 2026 |
| FTSE MIB (`FTSEMIB.MI`) | 40 | [FTSE MIB](https://en.wikipedia.org/wiki/FTSE_MIB) | 26 december 2026 |
| PSI (`PSI20.LS`) | 16 | [PSI-20](https://en.wikipedia.org/wiki/PSI-20) | 17 december 2026 |
| ATX (`^ATX`) | 20 | [Austrian Traded Index](https://en.wikipedia.org/wiki/Austrian_Traded_Index) | 28 mei 2026 |
| ISEQ (`^ISEQ`) | 19 | [ISEQ 20](https://en.wikipedia.org/wiki/ISEQ_20) | 3 juli 2026 |
| OMX Helsinki 25 (`^OMXH25`) | 25 | [OMX Helsinki 25](https://en.wikipedia.org/wiki/OMX_Helsinki_25) | 25 oktober 2026 |
| FTSE 100 (`^FTSE`) | 100 | [FTSE 100](https://en.wikipedia.org/wiki/FTSE_100_Index) | 26 december 2026 |
| FTSE 250 (`^FTMC`) | 250 | [FTSE 250](https://en.wikipedia.org/wiki/FTSE_250_Index) | 18 december 2026 |
| SMI (`^SSMI`) | 20 | [Swiss Market Index](https://en.wikipedia.org/wiki/Swiss_Market_Index) | 17 oktober 2026 |
| OMX Stockholm 30 (`^OMX`) | 30 | [OMX Stockholm 30](https://en.wikipedia.org/wiki/OMX_Stockholm_30) | 28 mei 2026 |
| OMX Copenhagen 25 (`^OMXC25`) | 25 | [OMX Copenhagen 25](https://en.wikipedia.org/wiki/OMX_Copenhagen_25) | 26 december 2026 |
| OBX (`OBX.OL`) | 24 | [OBX](https://en.wikipedia.org/wiki/OBX_Index) | 28 mei 2026 |

Elke ticker is op 30 december 2026 bij Yahoo opgevraagd, met zijn valuta. Waar een artikel alleen een naam geeft, is de ticker met de zoekfunctie van Yahoo gevonden en met de bedrijfsnaam vergeleken.

Weggelaten, omdat Yahoo geen koersen gaf:

| Aandeel | Index | Geprobeerde ticker | Reden |
|---|---|---|---|
| Irish Continental Group | ISEQ | `IR5B.IR` | Yahoo heeft geen koersen voor de notering in Dublin |
| Golden Ocean Group | OBX | `GOGL.OL` | Niet meer genoteerd |

Gemaakte keuzes:

- **ISEQ:** `^ISEQ` is de index van alle Ierse aandelen; de lijst bevat de aandelen van de ISEQ 20, de grootste.
- **Stockholm:** `^OMX` is de OMX Stockholm 30.
- **Een aandeel in meerdere indexen** is één regel, wordt één keer gedownload en wordt eerst met zijn nationale index vergeleken. Een bedrijf met een tweede notering in euro's gebruikt er één van: Airbus `AIR.DE`, ArcelorMittal `MT.AS`, Stellantis `STLAM.MI`, STMicroelectronics `STMMI.MI`.
- **Een andere valuta betekent een andere notering:** Shell is `SHELL.AS` in euro's in de AEX en `SHEL.L` in pence in de FTSE 100.
- **Vergelijken over valuta's heen:** de Stoxx 600 is een euro-index met aandelen in ponden, franken en kronen. De "vs index"-cijfers vergelijken koersveranderingen zonder om te rekenen, dus voor die aandelen zit er geen wisselkoers in.

Resultaat van de dekkingsrun op 30 december 2026 met alle 1056 instrumenten (5 jaar): elke ticker geeft iets terug, **maar de index AMS Next 20 heeft geen bruikbare historie**:

- `ASCX.AS` geeft voor elke recente periode alleen de nieuwste dag. Als alles wordt gevraagd, geeft hij 2005 tot 18 december 2015 en daarna niets tot nu. De grafiek van de index heeft dat gat, en de "vs AMS Next 20"-cijfers van zijn aandelen blijven leeg tot de app genoeg dagen heeft opgeslagen. De aandelen zelf zijn compleet. `ASCXG.AS` en `ASCXN.AS`, de rendementsvarianten, zijn niet beter.
- Elke andere index heeft een volledige historie. `^OMXC25` mist 35 dagen.
- Sommige aandelen missen een paar dagen, vooral waar hun beurs gesloten was op een dag dat de andere aandelen van hun index handelden.

## 6. De Amerikaanse en wereldindices

Gelezen op 31 december 2026. Alleen de lijsten van de Nikkei, Bovespa en Nasdaq komen van de beurs of de indexaanbieder zelf. De andere komen van Wikipedia of van een derde partij, zijn **niet** officieel en zijn **niet** met de indexaanbieders vergeleken. De datum is die van de lijst: voor Wikipedia de dag waarop het artikel voor het laatst is gewijzigd.

| Index (ticker) | Stocks | Bron | Datum |
|---|---|---|---|
| S&P 500 (`^GSPC`) | 503 | [Wikipedia](https://en.wikipedia.org/wiki/List_of_S%26P_500_companies) | 23 december 2026 |
| Dow Jones (`^DJI`) | 30 | [Wikipedia](https://en.wikipedia.org/wiki/Dow_Jones_Industrial_Average) | 28 december 2026 |
| Nasdaq 100 (`^NDX`) | 101 | [Wikipedia](https://en.wikipedia.org/wiki/Nasdaq-100) | 24 november 2026 |
| Nasdaq Composite (`^IXIC`) | 3348 | [Symboollijst van Nasdaq Trader](https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt) | 30 december 2026 |
| Russell 2000 (`^RUT`) | 1935 | [whichindex.com](https://whichindex.com/indexes/russell-2000/), een derde partij | 30 november 2026 |
| VIX (`^VIX`) | 0 | De VIX heeft geen aandelen | |
| Nikkei 225 (`^N225`) | 225 | [Nikkei](https://indexes.nikkei.co.jp/en/nkave/index/component?idx=nk225) | 31 december 2026 |
| Hang Seng (`^HSI`) | 85 | [Wikipedia](https://en.wikipedia.org/wiki/Hang_Seng_Index) | 30 december 2026 |
| ASX 200 (`^AXJO`) | 194 | [Wikipedia](https://en.wikipedia.org/wiki/S%26P/ASX_200) | 8 december 2026 |
| TSX Composite (`^GSPTSE`) | 212 | [Wikipedia](https://en.wikipedia.org/wiki/S%26P/TSX_Composite_Index) | 16 oktober 2026 |
| Bovespa (`^BVSP`) | 76 | [B3](https://www.b3.com.br/en_us/market-data-and-indices/indices/broad-indices/indice-ibovespa-ibovespa-composition-index-portfolio.htm) | 30 december 2026 |
| Nifty 50 (`^NSEI`) | 50 | [Wikipedia](https://en.wikipedia.org/wiki/NIFTY_50) | 1 december 2026 |

Zo zijn de lijsten gemaakt:

- **Dow en Nasdaq 100:** de artikelen geven alleen bedrijfsnamen. De tickers zijn op naam gezocht in de lijst van de S&P 500 en de symboollijst van Nasdaq, en met de hand waar dat niet lukte.
- **Nasdaq Composite:** de symboollijst noemt wat op Nasdaq genoteerd is, niet de index. Gewone aandelen en certificaten (depositary shares) zijn gehouden; fondsen, testnoteringen, preferente aandelen, warrants, units, claimrechten en obligaties niet. Dit ligt dicht bij de index maar is niet hetzelfde.
- **Russell 2000:** van FTSE Russell is geen gratis lijst gevonden, en de bestanden van de fondsbeheerders konden niet worden gedownload. De lijst is wat een site van een derde partij maakt van de posities van de iShares Russell 2000 ETF (IWM) per 30 november 2026. Dit is de zwakste van deze bronnen.
- **Een aandeel in meerdere indices** is één regel, wordt één keer gedownload en wordt vergeleken met de eerste van deze die het heeft: S&P 500, Dow, Nasdaq 100, Russell 2000, Nasdaq Composite.
- **Een andere notering van een bedrijf** is een eigen regel: ASML is `ASML.AS` in euro's in de AEX en `ASML` in dollars in de Nasdaq 100.

Elke ticker is op 31 december 2026 bij Yahoo opgevraagd (een maand aan koersen). Van de aandelen buiten de Verenigde Staten is ook de valuta opgevraagd; de Amerikaanse noteringen worden als dollars aangenomen. Alle 12 indices hebben een volledige historie van vijf jaar. De historie van de afzonderlijke aandelen is **niet** op gaten gecontroleerd.

Weggelaten omdat Yahoo geen recente koersen gaf, meestal na een overname of beëindigde notering:

| Index | Tickers | Reden |
|---|---|---|
| Russell 2000 | `ADRO`, `PDLI`, `SBT`, `THRD` en drie regels zonder bruikbare ticker | Geen koersen |
| ASX 200 | `ASK.AX`, `IFL.AX`, `MFG.AX`, `NSR.AX`, `QUB.AX`, `XYX.AX` | Geen koersen, of geen na oktober 2026 |
| TSX Composite | `ARX.TO`, `BLX.TO`, `HWX.TO`, `IIP-UN.TO`, `LB.TO`, `OLA.TO`, `SES.TO`, `TXG.TO` | Geen koersen, of geen na november 2026 |
