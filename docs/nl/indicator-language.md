# Indicatortaal: specificatie

Met de eigen indicatortaal beschrijf je in een paar regels je eigen technische indicator. Het lijkt op Python-uitdrukkingen, maar het is geen Python: een script kan alleen rekenen met de koersen van één instrument en zeggen wat getekend moet worden. Het kan geen bestanden lezen of schrijven, het netwerk niet gebruiken en niets starten.

## Uitgangspunten

De taal volgt de Zen of Python (PEP 20):

- **Eenvoudig:** er zijn geen lussen, geen blokken en geen eigen functies. Een berekening werkt op alle dagen tegelijk.
- **Expliciet:** je zegt wat er getekend wordt en waar, met `line()` of `panel()`. Niets wordt per ongeluk getekend.
- **Leesbaar:** één opdracht per regel, en namen die jij kiest voor de stappen.
- **Plat:** niets is ingesprongen.

## Een script

```python
# Het verschil tussen twee exponentiële gemiddelden.
fast = ema(close, 12)
slow = ema(close, 26)
panel(fast - slow, "Fast minus slow")
```

- Een script is een lijst opdrachten, één per regel. Een lange uitdrukking mag binnen haakjes op de volgende regels doorlopen.
- `#` begint commentaar tot het einde van de regel. Lege regels mogen.
- Regels worden niet ingesprongen.
- Een script heeft hoogstens 4000 tekens en 100 regels, met hoogstens 300 bewerkingen. Alle periodes samen zijn hoogstens 5000 dagen.

## Opdrachten

| Opdracht | Betekenis |
|---|---|
| `name = expression` | Geeft een uitkomst een naam, om in latere regels te gebruiken |
| `line(values, "label")` | Tekent de waarden als lijn in de koersgrafiek |
| `panel(values, "label")` | Tekent de waarden in een eigen paneel onder de grafiek |
| `level(number)` | Tekent een horizontale hulplijn in het paneel |

Regels:

- Een script heeft minstens één `line()` of `panel()`, en hoogstens 4. Het gebruikt een van de twee, niet allebei: een indicator wordt op één plek getekend.
- `level()` hoort alleen bij `panel()`, hoogstens 4 keer.
- Het label mag weg. Het is een tekst tussen aanhalingstekens van hoogstens 40 tekens; zonder label wordt de naam van de indicator getoond.
- Een naam begint met een letter, bevat letters, cijfers en `_`, en krijgt één keer een waarde. Het kan niet de naam van een koers of van een functie zijn.

## Waarden

Een waarde is een **getal** (zoals `14` of `0.5`) of een **reeks**: één getal voor elke handelsdag. Rekenen met een reeks en een getal gebruikt het getal op elke dag.

Een dag kan geen waarde hebben: een **gat**. Een gemiddelde van 20 dagen heeft een gat op de eerste 19 dagen. Een gat blijft een gat: elke berekening die het gebruikt geeft op die dag een gat. Delen door nul, de wortel uit een negatief getal, de logaritme van nul of minder en een uitkomst die te groot is geven ook een gat.

## Koersen

| Naam | Betekenis |
|---|---|
| `open` | Openingskoers van de dag |
| `high` | Hoogste koers van de dag |
| `low` | Laagste koers van de dag |
| `close` | Slotkoers van de dag |
| `volume` | Aantal verhandelde aandelen (0 voor een index) |

## Operatoren

Van sterk naar zwak:

| Operatoren | Betekenis |
|---|---|
| `( )` | Haakjes |
| `**` | Macht |
| `-x` | Negatief |
| `*` `/` | Vermenigvuldigen, delen |
| `+` `-` | Optellen, aftrekken |
| `<` `<=` `>` `>=` `==` `!=` | Vergelijken: 1 als het waar is, 0 als het niet waar is |
| `not` | 1 als de waarde 0 is, anders 0 |
| `and` | 1 als beide niet 0 zijn |
| `or` | 1 als minstens één niet 0 is |
| `a if condition else b` | `a` op de dagen dat de voorwaarde niet 0 is, `b` op de andere dagen |

Vergelijk twee dingen tegelijk: schrijf `a < b and b < c`, niet `a < b < c`.

## Functies

`x` is een reeks (of een getal), `n` een periode in dagen.

| Functie | Uitkomst |
|---|---|
| `sma(x, n)` | Enkelvoudig voortschrijdend gemiddelde van de laatste `n` dagen |
| `ema(x, n)` | Exponentieel voortschrijdend gemiddelde |
| `rsi(x, n)` | Relative Strength Index, 0 tot 100 |
| `highest(x, n)` | Hoogste van de laatste `n` dagen, vandaag meegeteld |
| `lowest(x, n)` | Laagste van de laatste `n` dagen |
| `total(x, n)` | Som van de laatste `n` dagen |
| `stdev(x, n)` | Standaardafwijking van de laatste `n` dagen |
| `previous(x, n)` | De waarde van `n` dagen eerder; `n` mag weg en is dan 1 |
| `change(x, n)` | `x - previous(x, n)`; `n` mag weg |
| `atr(n)` | Average True Range van de koersen |
| `adx(n)` | Average Directional Index van de koersen |
| `obv()` | On-Balance Volume |
| `abs(x)` | Zonder minteken |
| `sqrt(x)` | Vierkantswortel |
| `log(x)` | Natuurlijke logaritme |
| `min(a, b)` | De kleinste van 2 of meer waarden, per dag |
| `max(a, b)` | De grootste van 2 of meer waarden, per dag |

De gemiddelden, RSI, ATR, ADX en OBV worden precies zo berekend als de ingebouwde indicatoren van de app.

Een periode is een geheel getal van 1 tot 1000, geschreven als getal of als een naam die een getal kreeg (`n = 14`). Hij kan niet uit koersen berekend worden.

## Grammatica

```text
script     = { statement NEWLINE }
statement  = name "=" expression
           | ( "line" | "panel" ) "(" expression [ "," text ] ")"
           | "level" "(" [ "-" ] number ")"
expression = choice
choice     = either [ "if" either "else" choice ]
either     = both { "or" both }
both       = negation { "and" negation }
negation   = "not" negation | comparison
comparison = sum [ ( "<" | "<=" | ">" | ">=" | "==" | "!=" ) sum ]
sum        = product { ( "+" | "-" ) product }
product    = factor { ( "*" | "/" ) factor }
factor     = "-" factor | power
power      = atom [ "**" factor ]
atom       = number | name | name "(" [ expression { "," expression } ] ")" | "(" expression ")"
```

## Niet toegestaan

Alles wat hier niet beschreven is wordt geweigerd voordat het script draait, met het regelnummer en de reden. Onder andere: `import`, `if`, `for`, `while`, `def`, `class` en `lambda`, attributen (`close.real`), indexeren (`close[0]`), lijsten en woordenboeken, andere tekst dan een label, namen die met `_` beginnen, en het aanroepen van iets dat niet in de tabel hierboven staat.

## Voorbeelden

Een voortschrijdend gemiddelde in de koersgrafiek:

```python
line(sma(close, 50), "50 day average")
```

MACD, met zijn signaallijn:

```python
macd = ema(close, 12) - ema(close, 26)
panel(macd, "MACD")
panel(ema(macd, 9), "Signal")
level(0)
```

RSI, uitgeschreven zoals de ingebouwde:

```python
panel(rsi(close, 14), "RSI")
level(30)
level(70)
```

Stochastische oscillator:

```python
top = highest(high, 14)
bottom = lowest(low, 14)
k = sma(100 * (close - bottom) / (top - bottom), 3)
panel(k, "%K")
panel(sma(k, 3), "%D")
level(20)
level(80)
```

Bollinger Bands:

```python
middle = sma(close, 20)
width = 2 * stdev(close, 20)
line(middle + width, "Upper")
line(middle - width, "Lower")
```

Hoe ver de slotkoers van zijn gemiddelde staat, in procenten:

```python
average = sma(close, 200)
panel(100 * (close / average - 1), "Above the 200 day average")
level(0)
```

Volume alleen op stijgende dagen:

```python
panel(volume if close > previous(close) else 0, "Up volume")
```
