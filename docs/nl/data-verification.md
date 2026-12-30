# Dataverificatie

Hoe we weten dat de instrumentenlijst en de Yahoo-prijzen vertrouwd kunnen worden (taak 2). Voer de checks opnieuw uit whenever de indexsamenstelling verandert, een ticker wordt toegevoegd, of prijzen er fout uitzien.

## 1. Welke aandelen in de AEX, AMX en AMS Next 20 zitten

De meegeleverde lijst is [src/aexapp/data/instruments.csv](../../src/aexapp/data/instruments.csv): de AEX, AMX en AMS Next 20 met hun aandelen, en de DAX (zie sectie 4).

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
