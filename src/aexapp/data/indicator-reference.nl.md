# Indicatortaal: naslag

Met "My indicators..." in een grafiek schrijf je in een paar regels een eigen indicator. Deze pagina laat zien hoe, noemt wat je kunt gebruiken en geeft voorbeelden om over te nemen.

## Je eerste indicator

```python
line(sma(close, 20), "20 day average")
```

`close` is de slotkoers van elke dag, `sma(close, 20)` het gemiddelde daarvan over 20 dagen, en `line()` tekent dat in de koersgrafiek. Plak het in het scriptvak, geef het een naam en kies "Save".

## Hoe je een script schrijft

- Eén opdracht per regel, en geen regel begint met spaties. Binnen haakjes mag je op de volgende regel doorgaan.
- `#` begint commentaar.
- `name = ...` bewaart een uitkomst voor latere regels. Een naam krijgt één keer een waarde.
- `line(values, "label")` tekent in de koersgrafiek, `panel(values, "label")` in een paneel eronder. Gebruik een van de twee, hoogstens 4 keer. Het label mag weg.
- `level(70)` tekent een horizontale lijn in een paneel, hoogstens 4 keer.

```python
# Twee gemiddelden en het verschil ertussen.
fast = sma(close, 10)
slow = sma(close, 50)
panel(fast - slow, "Difference")
level(0)
```

## Waarmee je kunt rekenen

| Je schrijft | Je krijgt |
|---|---|
| `open` `high` `low` `close` | De koersen van de dag |
| `volume` | Het aantal verhandelde aandelen |
| `+` `-` `*` `/` `**` | Rekenen; `**` is een macht |
| `<` `<=` `>` `>=` `==` `!=` | 1 als het waar is, 0 als niet |
| `and` `or` `not` | Voorwaarden samenvoegen en omdraaien |
| `a if condition else b` | `a` waar de voorwaarde geldt, anders `b` |

## Functies

| Functie | Wat die geeft |
|---|---|
| `sma(x, n)` | Het gemiddelde van de laatste `n` dagen |
| `ema(x, n)` | Een gemiddelde dat recente dagen zwaarder telt |
| `rsi(x, n)` | De Relative Strength Index, 0 tot 100 |
| `highest(x, n)` `lowest(x, n)` | De hoogste of laagste van de laatste `n` dagen |
| `total(x, n)` | De som van de laatste `n` dagen |
| `stdev(x, n)` | Hoeveel `x` schommelde in de laatste `n` dagen |
| `previous(x, n)` | Wat `x` `n` dagen geleden was; zonder `n`, gisteren |
| `change(x, n)` | Hoeveel `x` steeg of daalde in `n` dagen |
| `atr(n)` | De Average True Range: de gewone grootte van een dagbeweging |
| `adx(n)` | De sterkte van de trend, 0 tot 100 |
| `obv()` | On-Balance Volume |
| `abs(x)` `sqrt(x)` `log(x)` | Zonder minteken, vierkantswortel, natuurlijke logaritme |
| `min(a, b)` `max(a, b)` | De kleinste of grootste van twee of meer, per dag |

`x` is een koers, een eigen naam of een berekening. Een periode `n` is een geheel getal van 1 tot 1000.

## Dagen zonder waarde

Een gemiddelde van 50 dagen kan op de eerste 49 dagen niet berekend worden. Die dagen zijn leeg, en alles wat ermee berekend wordt ook. Hetzelfde gebeurt als je door nul deelt. Een index heeft geen volume: `volume` is daar 0.

## Voortschrijdende gemiddelden

Een kort en een lang gemiddelde in de koersgrafiek:

```python
line(sma(close, 20), "Short")
line(sma(close, 100), "Long")
```

Een gemiddelde met een band van 3 procent eromheen:

```python
middle = ema(close, 50)
line(middle * 1.03, "3% above")
line(middle * 0.97, "3% below")
```

## Oscillatoren

Momentum, de verandering over 10 dagen:

```python
panel(change(close, 10), "Momentum")
level(0)
```

Waar de slotkoers ligt tussen de hoogste en laagste van 14 dagen, van 0 tot 100:

```python
top = highest(high, 14)
bottom = lowest(low, 14)
panel(100 * (close - bottom) / (top - bottom), "Position")
level(20)
level(80)
```

Een gladgestreken RSI:

```python
panel(ema(rsi(close, 14), 5), "Smoothed RSI")
level(30)
level(70)
```

## Eigen verhoudingen

Volume vergeleken met zijn gemiddelde; boven 2 is een drukke dag:

```python
panel(volume / sma(volume, 20), "Volume ratio")
level(1)
level(2)
```

De grootte van een dagbeweging als percentage van de koers:

```python
panel(100 * atr(14) / close, "Daily range in percent")
```

Dagen waarop de koers boven zijn gemiddelde sluit bij een hoog volume:

```python
above = close > sma(close, 50)
busy = volume > 1.5 * sma(volume, 20)
panel(1 if above and busy else 0, "Signal")
```

## Als er iets mis is

Onder het scriptvak staat het regelnummer en wat er mis is, terwijl je typt.

| Melding | Wat je doet |
|---|---|
| `'x' has no value` | Controleer de spelling, of geef de naam op een eerdere regel een waarde |
| `There is no function` | Kijk in de tabel met functies |
| `takes 2 values` | Er ontbreekt een waarde of er is er een te veel |
| `The period of ...` | Schrijf een geheel getal van 1 tot 1000 |
| `Use line() or panel(), not both` | Maak er twee indicatoren van |
| `Do not indent lines` | Haal de spaties aan het begin van de regel weg |

Een script kan alleen rekenen en tekenen. Het kan geen bestanden openen, het internet niet gebruiken en niets op je computer veranderen.
