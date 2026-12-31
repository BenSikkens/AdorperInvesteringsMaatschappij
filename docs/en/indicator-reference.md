# Indicator language: reference

With "My indicators..." in a chart you write an indicator of your own in a few lines. This page shows how, lists what you can use and gives examples you can copy.

## Your first indicator

```python
line(sma(close, 20), "20 day average")
```

`close` is the closing price of every day, `sma(close, 20)` its average over 20 days, and `line()` draws that on the price chart. Paste it in the script box, give it a name and choose "Save".

## How a script is written

- One statement per line, and no line starts with spaces. Inside brackets you may go on to the next line.
- `#` starts a comment.
- `name = ...` keeps a result for later lines. A name gets a value once.
- `line(values, "label")` draws on the price chart, `panel(values, "label")` in a panel below it. Use one of the two, up to 4 times. The label may be left out.
- `level(70)` draws a horizontal line in a panel, up to 4 times.

```python
# Two averages and the difference between them.
fast = sma(close, 10)
slow = sma(close, 50)
panel(fast - slow, "Difference")
level(0)
```

## What you can calculate with

| You write | You get |
|---|---|
| `open` `high` `low` `close` | The prices of the day |
| `volume` | The number of shares traded |
| `+` `-` `*` `/` `**` | Calculating; `**` is a power |
| `<` `<=` `>` `>=` `==` `!=` | 1 when it is true, 0 when not |
| `and` `or` `not` | Joining and reversing conditions |
| `a if condition else b` | `a` where the condition holds, else `b` |

## Functions

| Function | What it gives |
|---|---|
| `sma(x, n)` | The average of the last `n` days |
| `ema(x, n)` | An average that weighs recent days more |
| `rsi(x, n)` | The Relative Strength Index, 0 to 100 |
| `highest(x, n)` `lowest(x, n)` | The highest or lowest of the last `n` days |
| `total(x, n)` | The sum of the last `n` days |
| `stdev(x, n)` | How much `x` varied over the last `n` days |
| `previous(x, n)` | What `x` was `n` days ago; without `n`, yesterday |
| `change(x, n)` | How much `x` rose or fell in `n` days |
| `atr(n)` | The Average True Range: the usual size of a day's move |
| `adx(n)` | The strength of the trend, 0 to 100 |
| `obv()` | On-Balance Volume |
| `abs(x)` `sqrt(x)` `log(x)` | Without minus sign, square root, natural logarithm |
| `min(a, b)` `max(a, b)` | The smallest or largest of two or more, per day |

`x` is a price, a name of your own or any calculation. A period `n` is a whole number from 1 to 1000.

## Days without a value

An average of 50 days cannot be calculated on the first 49 days. Those days are empty, and everything calculated from them is empty too. The same happens when you divide by zero. An index has no volume: `volume` is 0 there.

## Moving averages

A short and a long average on the price chart:

```python
line(sma(close, 20), "Short")
line(sma(close, 100), "Long")
```

An average with a band of 3 percent around it:

```python
middle = ema(close, 50)
line(middle * 1.03, "3% above")
line(middle * 0.97, "3% below")
```

## Oscillators

Momentum, the change over 10 days:

```python
panel(change(close, 10), "Momentum")
level(0)
```

Where the close lies between the highest and lowest of 14 days, from 0 to 100:

```python
top = highest(high, 14)
bottom = lowest(low, 14)
panel(100 * (close - bottom) / (top - bottom), "Position")
level(20)
level(80)
```

An RSI that is smoothed:

```python
panel(ema(rsi(close, 14), 5), "Smoothed RSI")
level(30)
level(70)
```

## Ratios of your own

Volume compared with its average; above 2 is a busy day:

```python
panel(volume / sma(volume, 20), "Volume ratio")
level(1)
level(2)
```

The size of a day's move as a percentage of the price:

```python
panel(100 * atr(14) / close, "Daily range in percent")
```

Days on which the price closes above its average on high volume:

```python
above = close > sma(close, 50)
busy = volume > 1.5 * sma(volume, 20)
panel(1 if above and busy else 0, "Signal")
```

## When something is wrong

Below the script box stands the line number and what is wrong, while you type.

| Message | What to do |
|---|---|
| `'x' has no value` | Check the spelling, or give the name a value on an earlier line |
| `There is no function` | Look in the table of functions |
| `takes 2 values` | A value is missing or there is one too many |
| `The period of ...` | Write a whole number from 1 to 1000 |
| `Use line() or panel(), not both` | Make two indicators |
| `Do not indent lines` | Remove the spaces at the start of the line |

A script can only calculate and draw. It cannot open files, use the internet or change anything on your computer.
