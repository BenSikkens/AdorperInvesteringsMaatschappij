# Data verification

How we know the instrument list and the Yahoo prices can be trusted (task 2). Re-run the checks whenever the index composition changes, a ticker is added, or prices look wrong.

## 1. Which stocks are in the AEX, AMX and AMS Next 20

The bundled list is [src/aexapp/data/instruments.csv](../../src/aexapp/data/instruments.csv): the AEX, AMX and AMS Next 20 with their stocks, and the DAX (see section 4); the other European indices are in section 5, the US and world indices in section 6.

| Index (ticker) | Stocks | Source and date |
|---|---|---|
| AEX (`^AEX`) | 30 | Composition on [Euronext](https://live.euronext.com/en/product/indices/NL0000000107-XAMS), dated 30 December 2026 |
| AMX (`^AMX`) | 25 | [Euronext](https://live.euronext.com/en/product/indices/NL0000249274-XAMS), dated 17 December 2026, with the change of 21 December (Wereldhave in, Randstad to the AEX) |
| AMS Next 20 (`ASCX.AS`) | 20 | [Euronext](https://live.euronext.com/en/product/indices/NL0000249142-XAMS), dated 28 December 2026 |

The lists were read on 30 December 2026 from a web search's copy of the Euronext pages, because the pages load their tables with a script. They have **not** been checked by eye on live.euronext.com. The December review was read from a [news copy of the Euronext announcement](https://www.marketscreener.com/news/euronext-n-announces-december-2026-quarterly-review-results-of-the-aex-family-ce7850dadd8dff2d).

The AScX no longer exists: in September 2025 it became the AMS Next 20, with 20 stocks, and the AEX grew from 25 to 30. Euronext reviews the indexes every quarter, so compare the three pages with the list in March, June, September and December.

Some stocks are listed where Yahoo's history is complete and current rather than in Amsterdam: Air France-KLM (`AF.PA`), Fagron (`FAGR.BR`), Vastned (`VASTB.BR`) and WDP (`WDP.BR`). All are quoted in euros.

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

Result of the run on 2026-12-30 with all 119 instruments (5 years): **missing or wrong tickers: none.** Listings younger than five years have a shorter history (for example CSG from 2026-01-23 and Triodos Bank from 2025-06-18). The only gap is `^AMX` on 2025-10-03.

## 3. Are the prices right: spot-check against Euronext

**Checklist** (about 10 minutes, do it after the first full load and again when prices look wrong):

1. Start the app once so the data is up to date, and close it.
2. Print what is stored: `.venv/bin/python -m aexapp.checks latest` (add `--days 10`, or `--symbols ^AEX ASML.AS` to narrow it). It lists the newest closes per instrument from the app's own database.
3. Open live.euronext.com (link below) and read the closing prices of at least 5 trading days for the index and 2 or 3 stocks. Skip the newest day: it can be provisional.
4. Type those values into a CSV (format below) and run `.venv/bin/python -m aexapp.checks compare my-euronext-closes.csv --stored`.
5. Write the result in the table at the end of this section. A difference of 0.005 or less is a match; anything bigger, or `NO PRICE`, goes in the task or backlog as a data problem.

`--stored` compares what the app holds, which is what you see on screen. Without it, `compare` fetches fresh values from Yahoo instead, which tells you whether Yahoo itself is right but not whether our database is.

This step needs you, because Euronext's price data is not available to our code: the historical prices on live.euronext.com are loaded by the page itself and the full data feed is for licensed clients. We do not scrape it. Instead:

1. Open the AEX page on [live.euronext.com](https://live.euronext.com/en/product/indices/NL0000000107-XAMS) and use its **Historical data** download (or read the closing prices from the table) for the index and, if you like, a few stocks.
2. Pick at least 5 trading days. Write them to a CSV with this header (a template is in [scripts/examples/euronext_reference_template.csv](../../scripts/examples/euronext_reference_template.csv)):

   ```csv
   symbol,date,close
   ^AEX,2026-12-18,1116.69
   ASML.AS,2026-12-18,1322.60
   ```

   Use ISO dates (`YYYY-MM-DD`). A decimal comma works too (`"1116,69"` in quotes).
3. Run the comparison:

   ```bash
   .venv/bin/python -m aexapp.checks compare my-euronext-closes.csv --stored   # our database
   .venv/bin/python -m aexapp.checks compare my-euronext-closes.csv            # fresh from Yahoo
   ```

   It prints `ok`, `DIFFERENT` or `NO PRICE` for each, with the difference. Prices match when they differ by at most 0.005 (`--tolerance` changes this). The exit code is 1 if any value differs.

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

## 4. The DAX

The list holds the index `^GDAXI` plus 40 stocks with Xetra tickers (`.DE`). The names come from the German Wikipedia article "DAX" (table of November 2026). The last change it shows, Hochtief replacing Porsche Automobil Holding on 22 June 2026, matches [a news report](https://berlinherald.com/hochtief-enters-dax-on-june-22-ousting-porsche-automobil-holding/), and STOXX announced [no DAX changes in September 2026](https://stoxx.com/stoxx-announces-scheduled-adjustments-to-dax-blue-chip-indices-sep-3-2026/). It has **not** been compared with an official list from STOXX or Deutsche Börse.

Coverage run on 2026-12-30 (5 years), before the other indexes were added: all 67 instruments return prices, with no days missing. The newest day in Yahoo was 2026-12-28 for every instrument.

Spot-check of the index on 2026-12-30 against [finanzen.net](https://www.finanzen.net/index/dax/historisch), a German source. All nine closes match:

| Date | Yahoo and finanzen.net close |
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

The page refuses automated requests, so its values were read from a search engine's summary of it; open the page to confirm them. [boerse.de](https://www.boerse.de/historische-kurse/Dax/DE0008469008) shows different figures for the same days (26485 on 2026-12-28), probably from another price feed. The DAX stocks have not been spot-checked.

## 5. The other European indices

The stocks come from Wikipedia, read on 30 December 2026. These lists are **not** official and have **not** been compared with the index providers. The date is when the article last changed, which is not always when its list was last checked; the older ones are the most likely to be behind.

| Index (ticker) | Stocks | Wikipedia article | Changed on |
|---|---|---|---|
| MDAX (`^MDAXI`) | 50 | [MDAX](https://de.wikipedia.org/wiki/MDAX) (German) | 7 November 2026 |
| SDAX (`^SDAXI`) | 70 | [SDAX](https://de.wikipedia.org/wiki/SDAX) (German) | 7 November 2026 |
| TecDAX (`^TECDAX`) | 30 | [TecDAX](https://de.wikipedia.org/wiki/TecDAX) (German) | 7 November 2026 |
| BEL 20 (`^BFX`) | 20 | [BEL 20](https://en.wikipedia.org/wiki/BEL_20) | 18 October 2026 |
| CAC 40 (`^FCHI`) | 40 | [CAC 40](https://en.wikipedia.org/wiki/CAC_40) | 28 December 2026 |
| Euro Stoxx 50 (`^STOXX50E`) | 50 | [EURO STOXX 50](https://en.wikipedia.org/wiki/EURO_STOXX_50) | 28 December 2026 |
| Stoxx 600 (`^STOXX`) | 600 | [STOXX Europe 600](https://en.wikipedia.org/wiki/STOXX_Europe_600) | 26 December 2026 |
| IBEX 35 (`^IBEX`) | 35 | [IBEX 35](https://en.wikipedia.org/wiki/IBEX_35) | 12 August 2026 |
| FTSE MIB (`FTSEMIB.MI`) | 40 | [FTSE MIB](https://en.wikipedia.org/wiki/FTSE_MIB) | 26 December 2026 |
| PSI (`PSI20.LS`) | 16 | [PSI-20](https://en.wikipedia.org/wiki/PSI-20) | 17 December 2026 |
| ATX (`^ATX`) | 20 | [Austrian Traded Index](https://en.wikipedia.org/wiki/Austrian_Traded_Index) | 28 May 2026 |
| ISEQ (`^ISEQ`) | 19 | [ISEQ 20](https://en.wikipedia.org/wiki/ISEQ_20) | 3 July 2026 |
| OMX Helsinki 25 (`^OMXH25`) | 25 | [OMX Helsinki 25](https://en.wikipedia.org/wiki/OMX_Helsinki_25) | 25 October 2026 |
| FTSE 100 (`^FTSE`) | 100 | [FTSE 100](https://en.wikipedia.org/wiki/FTSE_100_Index) | 26 December 2026 |
| FTSE 250 (`^FTMC`) | 250 | [FTSE 250](https://en.wikipedia.org/wiki/FTSE_250_Index) | 18 December 2026 |
| SMI (`^SSMI`) | 20 | [Swiss Market Index](https://en.wikipedia.org/wiki/Swiss_Market_Index) | 17 October 2026 |
| OMX Stockholm 30 (`^OMX`) | 30 | [OMX Stockholm 30](https://en.wikipedia.org/wiki/OMX_Stockholm_30) | 28 May 2026 |
| OMX Copenhagen 25 (`^OMXC25`) | 25 | [OMX Copenhagen 25](https://en.wikipedia.org/wiki/OMX_Copenhagen_25) | 26 December 2026 |
| OBX (`OBX.OL`) | 24 | [OBX](https://en.wikipedia.org/wiki/OBX_Index) | 28 May 2026 |

Every ticker was asked for at Yahoo on 30 December 2026, with its currency. Where an article gives a name only, the ticker was found with Yahoo's search and checked against the company name.

Left out, because Yahoo returned no prices:

| Stock | Index | Ticker tried | Reason |
|---|---|---|---|
| Irish Continental Group | ISEQ | `IR5B.IR` | Yahoo has no prices for the Dublin listing |
| Golden Ocean Group | OBX | `GOGL.OL` | No longer listed |

Choices made:

- **ISEQ:** `^ISEQ` is the index of all Irish shares; the list holds the stocks of the ISEQ 20, its largest ones.
- **Stockholm:** `^OMX` is the OMX Stockholm 30.
- **A stock in several indices** is one row, downloaded once, and compared with its national index first. A company with a second euro listing uses one of them: Airbus `AIR.DE`, ArcelorMittal `MT.AS`, Stellantis `STLAM.MI`, STMicroelectronics `STMMI.MI`.
- **Another currency means another listing:** Shell is `SHELL.AS` in euros in the AEX and `SHEL.L` in pence in the FTSE 100.
- **Comparing across currencies:** the Stoxx 600 is a euro index with shares in pounds, francs and kronor. The "vs index" figures compare price changes without converting, so for those shares they include no exchange rate.

Result of the coverage run on 30 December 2026 with all 1056 instruments (5 years): every ticker returns something, **but the AMS Next 20 index does not have a usable history**:

- `ASCX.AS` gives only the newest day for any recent period. Asked for everything, it gives 2005 to 18 December 2015 and nothing from then until now. The index chart has that hole, and the "vs AMS Next 20" figures of its stocks stay empty until enough days have been stored by the app. Its stocks themselves are complete. `ASCXG.AS` and `ASCXN.AS`, the return variants, are no better.
- Every other index has a full history. `^OMXC25` misses 35 days.
- Some stocks miss a few days, mostly where their exchange was closed on a day that the other stocks of their index traded.

## 6. The US and world indices

Read on 31 December 2026. Only the Nikkei, Bovespa and Nasdaq lists come from the exchange or index provider itself. The others are from Wikipedia or a third party, are **not** official and have **not** been compared with the index providers. The date is that of the list: for Wikipedia, when the article last changed.

| Index (ticker) | Stocks | Source | Dated |
|---|---|---|---|
| S&P 500 (`^GSPC`) | 503 | [Wikipedia](https://en.wikipedia.org/wiki/List_of_S%26P_500_companies) | 23 December 2026 |
| Dow Jones (`^DJI`) | 30 | [Wikipedia](https://en.wikipedia.org/wiki/Dow_Jones_Industrial_Average) | 28 December 2026 |
| Nasdaq 100 (`^NDX`) | 101 | [Wikipedia](https://en.wikipedia.org/wiki/Nasdaq-100) | 24 November 2026 |
| Nasdaq Composite (`^IXIC`) | 3348 | [Nasdaq Trader symbol directory](https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt) | 30 December 2026 |
| Russell 2000 (`^RUT`) | 1935 | [whichindex.com](https://whichindex.com/indexes/russell-2000/), a third party | 30 November 2026 |
| VIX (`^VIX`) | 0 | The VIX has no stocks | |
| Nikkei 225 (`^N225`) | 225 | [Nikkei](https://indexes.nikkei.co.jp/en/nkave/index/component?idx=nk225) | 31 December 2026 |
| Hang Seng (`^HSI`) | 85 | [Wikipedia](https://en.wikipedia.org/wiki/Hang_Seng_Index) | 30 December 2026 |
| ASX 200 (`^AXJO`) | 194 | [Wikipedia](https://en.wikipedia.org/wiki/S%26P/ASX_200) | 8 December 2026 |
| TSX Composite (`^GSPTSE`) | 212 | [Wikipedia](https://en.wikipedia.org/wiki/S%26P/TSX_Composite_Index) | 16 October 2026 |
| Bovespa (`^BVSP`) | 76 | [B3](https://www.b3.com.br/en_us/market-data-and-indices/indices/broad-indices/indice-ibovespa-ibovespa-composition-index-portfolio.htm) | 30 December 2026 |
| Nifty 50 (`^NSEI`) | 50 | [Wikipedia](https://en.wikipedia.org/wiki/NIFTY_50) | 1 December 2026 |

How the lists were made:

- **Dow and Nasdaq 100:** the articles give company names only. The tickers were matched on the name against the S&P 500 list and the Nasdaq symbol directory, the ones that did not match by hand.
- **Nasdaq Composite:** the directory lists what is quoted on Nasdaq, not the index. Kept are common stocks, ordinary shares and depositary shares; left out are funds, test issues, preferred shares, warrants, units, rights and notes. This is close to the index but not the same.
- **Russell 2000:** FTSE Russell publishes no free list that was found, and the fund managers' files could not be downloaded. The list is what a third-party site makes of the holdings of the iShares Russell 2000 ETF (IWM) as of 30 November 2026. It is the weakest of these sources.
- **A stock in several indices** is one row, downloaded once, and compared with the first of these that has it: S&P 500, Dow, Nasdaq 100, Russell 2000, Nasdaq Composite.
- **Another listing of a company** is its own row: ASML is `ASML.AS` in euros in the AEX and `ASML` in dollars in the Nasdaq 100.

Every ticker was asked for at Yahoo on 31 December 2026 (one month of prices). The currency of the stocks outside the United States was asked for too; the US listings are taken to be in dollars. All 12 indices have a full five-year history. The history of the individual stocks was **not** checked for holes.

Left out, because Yahoo returned no recent prices, mostly after a takeover or delisting:

| Index | Tickers | Reason |
|---|---|---|
| Russell 2000 | `ADRO`, `PDLI`, `SBT`, `THRD` and three lines without a usable ticker | No prices |
| ASX 200 | `ASK.AX`, `IFL.AX`, `MFG.AX`, `NSR.AX`, `QUB.AX`, `XYX.AX` | No prices, or none after October 2026 |
| TSX Composite | `ARX.TO`, `BLX.TO`, `HWX.TO`, `IIP-UN.TO`, `LB.TO`, `OLA.TO`, `SES.TO`, `TXG.TO` | No prices, or none after November 2026 |
