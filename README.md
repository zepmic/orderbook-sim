# orderbook-sim

A limit order book with a matching engine, plus a few simple simulated traders. The goal is to watch how spread and depth come out of order flow. It is a simulation only: no real orders, no exchange connections, no API keys.

## Idea

The book holds buy and sell limit orders at price levels (ticks). Incoming orders are matched against it with price-time priority. On top of that, simple agents such as a market maker and noise traders generate order flow, so the book can be observed and measured over time.

## Event log

Every successful add, cancel and modify is appended to `OrderBook.events`, followed by the trades an order produced. `OrderBook.replay(events)` builds a fresh book from such a log. Trade events are not applied during replay, since matching is deterministic and regenerates them.

## Simulation time

`SimClock` holds the current time in integer ticks, and `EventQueue` runs scheduled actions in time order. Actions due at the same tick run in the order they were scheduled. `run_until(end)` runs everything due up to `end`, including actions that are scheduled along the way.

## Agents

A trader subclasses `Agent` and overrides `on_time(now)`, `on_market_data(data)` or both. `MarketData` holds a timestamp, a depth snapshot and a tuple of trades. The hooks do not touch the book. They return `NewOrder` and `CancelOrder` requests, where `ref` is a number the agent picks so it can cancel that order later. Nothing connects agents to the clock or the book yet.

`NoiseTrader` sends orders as a Poisson process with a given rate per tick. Each one has a random side and quantity and is either a market order or a limit order. Buys are priced at or below the latest mid price and sells at or above it, and the chance of a price falls off with its distance from the mid as a power law. It takes a `random.Random`, so a seed reproduces the run. It never cancels.

## Performance

Each book side keeps an index from order id to price level and a heap of price levels, so cancel, lookup and best price do not scan the book. `benchmarks/bench_book.py` times a seeded random flow of limit orders, market orders and cancels:

```bash
PYTHONPATH=src python benchmarks/bench_book.py 100000 1
```

## Layout

```
src/orderbook_sim/   source code (order book, matching engine, agents)
tests/               pytest tests
benchmarks/          timing script
```

## Examples

Not written yet. Runnable example scripts will go here, starting with a basic simulation run that prints the state of the book.

## Development

```bash
pip install -e ".[dev]"
python -m pytest -q
```
