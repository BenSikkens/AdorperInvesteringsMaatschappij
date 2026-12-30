# Indicator language: specification

The custom indicator language lets you describe your own technical indicator in a few lines. It looks like Python expressions, but it is not Python: a script can only calculate with the prices of one instrument and say what to draw. It cannot read or write files, use the network or start anything.

## Principles

The language follows the Zen of Python (PEP 20):

- **Simple:** there are no loops, no blocks and no functions of your own. A calculation works on all days at once.
- **Explicit:** you say what is drawn and where, with `line()` or `panel()`. Nothing is drawn by accident.
- **Readable:** one statement per line, and names you choose for the steps.
- **Flat:** nothing is indented.

## A script

```python
# The difference between two exponential averages.
fast = ema(close, 12)
slow = ema(close, 26)
panel(fast - slow, "Fast minus slow")
```

- A script is a list of statements, one per line. A long expression may continue on the next lines inside brackets.
- `#` starts a comment that runs to the end of the line. Empty lines are allowed.
- Lines are not indented.
- A script is at most 4000 characters and 100 lines, with at most 300 operations. All its periods together are at most 5000 days.

## Statements

| Statement | Meaning |
|---|---|
| `name = expression` | Gives a result a name, to use in later lines |
| `line(values, "label")` | Draws the values as a line on the price chart |
| `panel(values, "label")` | Draws the values in a panel of their own below the chart |
| `level(number)` | Draws a horizontal reference line in the panel |

Rules:

- A script has at least one `line()` or `panel()`, and at most 4. It uses one of the two, not both: an indicator is drawn in one place.
- `level()` goes only with `panel()`, at most 4 times.
- The label is optional. It is a text between quotes of at most 40 characters; without it the name of the indicator is shown.
- A name starts with a letter, holds letters, digits and `_`, and is given a value once. It cannot be the name of a price or of a function.

## Values

A value is either a **number** (such as `14` or `0.5`) or a **series**: one number for every trading day. Calculating with a series and a number uses the number on every day.

A day can have no value: a **gap**. An average of 20 days has a gap on the first 19 days. A gap stays a gap: every calculation that uses it gives a gap on that day. Dividing by zero, the square root of a negative number, the logarithm of zero or less and a result too large to hold also give a gap.

## Prices

| Name | Meaning |
|---|---|
| `open` | Opening price of the day |
| `high` | Highest price of the day |
| `low` | Lowest price of the day |
| `close` | Closing price of the day |
| `volume` | Number of shares traded (0 for an index) |

## Operators

From strongest to weakest:

| Operators | Meaning |
|---|---|
| `( )` | Brackets |
| `**` | Power |
| `-x` | Negative |
| `*` `/` | Multiply, divide |
| `+` `-` | Add, subtract |
| `<` `<=` `>` `>=` `==` `!=` | Compare: 1 when true, 0 when false |
| `not` | 1 when the value is 0, otherwise 0 |
| `and` | 1 when both are not 0 |
| `or` | 1 when at least one is not 0 |
| `a if condition else b` | `a` on the days the condition is not 0, `b` on the other days |

Compare two things at a time: write `a < b and b < c`, not `a < b < c`.

## Functions

`x` is a series (or a number), `n` a period in days.

| Function | Result |
|---|---|
| `sma(x, n)` | Simple moving average of the last `n` days |
| `ema(x, n)` | Exponential moving average |
| `rsi(x, n)` | Relative Strength Index, 0 to 100 |
| `highest(x, n)` | Highest of the last `n` days, today included |
| `lowest(x, n)` | Lowest of the last `n` days |
| `total(x, n)` | Sum of the last `n` days |
| `stdev(x, n)` | Standard deviation of the last `n` days |
| `previous(x, n)` | The value of `n` days before; `n` may be left out and is then 1 |
| `change(x, n)` | `x - previous(x, n)`; `n` may be left out |
| `atr(n)` | Average True Range of the prices |
| `adx(n)` | Average Directional Index of the prices |
| `obv()` | On-Balance Volume |
| `abs(x)` | Without the minus sign |
| `sqrt(x)` | Square root |
| `log(x)` | Natural logarithm |
| `min(a, b)` | The smallest of 2 or more values, day by day |
| `max(a, b)` | The largest of 2 or more values, day by day |

The averages, the RSI, ATR, ADX and OBV are calculated exactly as the built-in indicators of the app.

A period is a whole number from 1 to 1000, written as a number or as a name that was given a number (`n = 14`). It cannot be calculated from prices.

## Grammar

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

## Not allowed

Everything that is not described here is refused before the script runs, with the number of the line and the reason. Among others: `import`, `if`, `for`, `while`, `def`, `class` and `lambda`, attributes (`close.real`), indexing (`close[0]`), lists and dictionaries, text other than a label, names starting with `_`, and calling anything that is not in the table above.

## Examples

A moving average on the price chart:

```python
line(sma(close, 50), "50 day average")
```

MACD, with its signal line:

```python
macd = ema(close, 12) - ema(close, 26)
panel(macd, "MACD")
panel(ema(macd, 9), "Signal")
level(0)
```

RSI, written out as the built-in one:

```python
panel(rsi(close, 14), "RSI")
level(30)
level(70)
```

Stochastic oscillator:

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

How far the close is from its average, in percent:

```python
average = sma(close, 200)
panel(100 * (close / average - 1), "Above the 200 day average")
level(0)
```

Volume only on rising days:

```python
panel(volume if close > previous(close) else 0, "Up volume")
```
