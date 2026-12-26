# Dataverificatie

Hoe we weten dat de instrumentenlijst en de Yahoo-prijzen vertrouwd kunnen worden (taak 2). Voer de checks opnieuw uit whenever de indexsamenstelling verandert, een ticker wordt toegevoegd, of prijzen er fout uitzien.

## 1. Welke aandelen zitten in de AEX

De meegeleverde lijst is [src/aexapp/data/instruments.csv](../../src/aexapp/data/instruments.csv): de index `^AEX` plus 25 aandelen.

| Bewijs | Dekt | Datum |
|---|---|---|
| [Euronext AEX index samenstelling (PDF)](https://live.euronext.com/sites/default/files/documentation/index-composition/AEX_Index_Composition.pdf), officieel, publiek | De 20 grootste naar gewicht: ASML, Shell, Unilever, ING, RELX, Prosus, ASM International, Ahold Delhaize, Adyen, ABN AMRO, ArcelorMittal, NN Group, Heineken, DSM-Firmenich, Philips, Wolters Kluwer, UMG, KPN, BESI, ASR Nederland | 30 september 2026 |
| Wikipedia "AEX index", citerend dezelfde Euronext PDF | Alle 25, met toevoeging van Aegon, AkzoNobel, Exor, IMCD en Randstad | 31 december 2024 |

Euronext's publieke PDF is een beperkte weergave: hij listeert alleen de top 20 en zegt dat de volledige samenstelling beschikbaar is voor gelicenseerde clients. De andere vijf (Aegon, AkzoNobel, Exor, IMCD, Randstad) zijn daarom **niet bevestigd door Euronext voor vandaag**. Het zijn de vijf namen die de 25 compleet maken in de december 2024 lijst, en geen van hen spreekt de 2026 PDF tegen, maar een wijziging in de kleinste gewichten zou daar niet zichtbaar zijn. De eerdere versie van onze lijst had argenx in plaats van RELX; de PDF toont dat RELX in de index zit, dus dat is gecorrigeerd.

Om opnieuw te controleren: download de PDF hierboven, vergelijk de top 20, en kijk op de Euronext index pagina voor de rest als je toegang hebt.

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
