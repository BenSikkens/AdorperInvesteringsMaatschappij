# Data verification

How we know the instrument list and the Yahoo prices can be trusted (task 2). Re-run the checks whenever the index composition changes, a ticker is added, or prices look wrong.

## 1. Which stocks are in the AEX

The bundled list is [src/aexapp/data/instruments.csv](../src/aexapp/data/instruments.csv): the index `^AEX` plus 25 stocks.

| Evidence | Covers | Date |
|---|---|---|
| [Euronext AEX index composition (PDF)](https://live.euronext.com/sites/default/files/documentation/index-composition/AEX_Index_Composition.pdf), official, public | The 20 largest by weight: ASML, Shell, Unilever, ING, RELX, Prosus, ASM International, Ahold Delhaize, Adyen, ABN AMRO, ArcelorMittal, NN Group, Heineken, DSM-Firmenich, Philips, Wolters Kluwer, UMG, KPN, BESI, ASR Nederland | 30 September 2026 |
| Wikipedia "AEX index", citing the same Euronext PDF | All 25, adding Aegon, AkzoNobel, Exor, IMCD and Randstad | 31 December 2024 |

Euronext's public PDF is a limited view: it lists only the top 20 and says the full composition is available to licensed clients. The other five (Aegon, AkzoNobel, Exor, IMCD, Randstad) are therefore **not confirmed by Euronext for today**. They are the five names that complete the 25 in the December 2024 list, and none of them contradicts the 2026 PDF, but a change in the smallest weights would not show up there. The earlier version of our list had argenx instead of RELX; the PDF shows RELX is in the index, so that was corrected.

To re-check: download the PDF above, compare the top 20, and look at the Euronext index page for the rest if you have access.

## 2. Does Yahoo have every ticker

```bash
.venv/bin/python -m aexapp.checks coverage            # last 5 years
.venv/bin/python -m aexapp.checks coverage --years 10
```

The command asks Yahoo for every instrument and prints a table (rows, first and last day, days missing), then lists missing or wrong tickers. The exit code is 1 when any ticker returns nothing.

Result of the run on 2026-12-24 (5 years, 2021-12-25 to 2026-12-24):

- All 26 instruments (`^AEX` and 25 stocks, all `.AS`) return prices. **Missing or wrong tickers: none.**
- Most stocks have 1,278 days. Shorter histories are real listing dates, not gaps: DSM-Firmenich from 2023-04-18, Exor from 2022-08-12.
- **One Yahoo gap:** `^AEX` has no row for 2026-12-22 although every stock traded. The index series ends 2026-12-21 while the stocks end 2026-12-22.
- The newest trading day (2026-12-23) was not yet in Yahoo for any instrument when the check ran. Treat the latest day as provisional (see the update behaviour in [architecture.md](architecture.md)).

The gap check treats a day as a trading day when at least half of the instruments have a price, so a gap in the index itself shows up.

## 3. Are the prices right: spot-check against Euronext

This step needs you, because Euronext's price data is not available to our code: the historical prices on live.euronext.com are loaded by the page itself and the full data feed is for licensed clients. We do not scrape it. Instead:

1. Open the AEX page on [live.euronext.com](https://live.euronext.com/en/product/indices/NL0000000107-XAMS) and use its **Historical data** download (or read the closing prices from the table) for the index and, if you like, a few stocks.
2. Pick at least 5 trading days. Write them to a CSV with this header (a template is in [scripts/examples/euronext_reference_template.csv](../scripts/examples/euronext_reference_template.csv)):

   ```csv
   symbol,date,close
   ^AEX,2026-12-18,1116.69
   ASML.AS,2026-12-18,1322.60
   ```

   Use ISO dates (`YYYY-MM-DD`). A decimal comma works too (`"1116,69"` in quotes).
3. Run the comparison:

   ```bash
   .venv/bin/python -m aexapp.checks compare my-euronext-closes.csv
   ```

   It fetches those days from Yahoo and prints `ok`, `DIFFERENT` or `NO PRICE` for each, with the difference. Prices match when they differ by at most 0.005 (`--tolerance` changes this). The exit code is 1 if any value differs.

The comparison logic itself is tested, and you can see what the output looks like without Euronext data:

```bash
.venv/bin/python scripts/examples/compare_demo.py
```

That demo uses our own closes as a stand-in reference, so its values are **not** from Euronext.

Record the outcome of your spot-check here when done:

| Date checked | Symbols | Days compared | Result |
|---|---|---|---|
| _not done yet_ | | | |

Expected causes of small differences: Yahoo's index close can be taken a few seconds earlier or later than Euronext's official close, and stock closes can differ when Yahoo includes after-auction trades. Large differences, or a run of days with `NO PRICE`, point to a real data problem and should be noted in the task.
