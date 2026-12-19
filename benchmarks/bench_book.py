"""Time the order book on a seeded random order flow.

Usage: python benchmarks/bench_book.py [num_orders] [seed]
"""

import random
import sys
import time

from orderbook_sim.model import Order, OrderType, Side
from orderbook_sim.orderbook import OrderBook


def run(num_orders: int, seed: int) -> dict[str, float]:
    """Feed a mix of limit orders, market orders and cancels; return timings."""
    rng = random.Random(seed)
    book = OrderBook()
    resting: list[int] = []
    cancels = 0
    start = time.perf_counter()
    for i in range(1, num_orders + 1):
        roll = rng.random()
        side = rng.choice((Side.BUY, Side.SELL))
        if roll < 0.2 and resting:
            idx = rng.randrange(len(resting))
            resting[idx], resting[-1] = resting[-1], resting[idx]
            try:
                book.cancel(resting.pop())
                cancels += 1
            except KeyError:
                pass  # already filled
        elif roll < 0.3:
            book.add_market(Order(i, side, OrderType.MARKET, None, rng.randint(1, 20), i))
        else:
            price = 10_000 + rng.randint(-200, 200)
            book.add_limit(Order(i, side, OrderType.LIMIT, price, rng.randint(1, 20), i))
            resting.append(i)
        if i % 50 == 0:
            book.depth(5)
    elapsed = time.perf_counter() - start
    return {
        "orders": num_orders,
        "cancels": cancels,
        "events": len(book.events),
        "seconds": elapsed,
        "orders_per_second": num_orders / elapsed,
    }


def main() -> None:
    num_orders = int(sys.argv[1]) if len(sys.argv) > 1 else 100_000
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    for key, value in run(num_orders, seed).items():
        print(f"{key}: {value:,.2f}" if isinstance(value, float) else f"{key}: {value:,}")


if __name__ == "__main__":
    main()
