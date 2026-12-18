import random

import pytest

from orderbook_sim.model import Order, OrderType, Side
from orderbook_sim.orderbook import OrderBook

BIG = 10**6


def resting_qty(book: OrderBook) -> int:
    depth = book.depth(BIG)
    return sum(level.qty for level in depth.bids) + sum(level.qty for level in depth.asks)


def run_random_session(seed: int, steps: int = 400) -> None:
    """Apply random actions and check the invariants after every one."""
    rng = random.Random(seed)
    book = OrderBook()
    expected = 0
    issued: list[int] = []
    for ts in range(steps):
        action = rng.random()
        if action < 0.55:
            oid = len(issued) + 1
            issued.append(oid)
            order = Order(
                id=oid,
                side=rng.choice(list(Side)),
                order_type=OrderType.LIMIT,
                price=rng.randint(95, 105),
                qty=rng.randint(1, 10),
                ts=ts,
            )
            traded = sum(t.qty for t in book.add_limit(order))
            expected += order.qty - 2 * traded
        elif action < 0.7:
            oid = len(issued) + 1
            issued.append(oid)
            order = Order(
                id=oid,
                side=rng.choice(list(Side)),
                order_type=OrderType.MARKET,
                price=None,
                qty=rng.randint(1, 15),
                ts=ts,
            )
            traded = sum(t.qty for t in book.add_market(order))
            assert traded <= order.qty
            expected -= traded
        elif issued and action < 0.85:
            try:
                expected -= book.cancel(rng.choice(issued)).qty
            except KeyError:
                pass
        elif issued:
            oid = rng.choice(issued)
            before = book.bids.get(oid) or book.asks.get(oid)
            if before is not None:
                try:
                    after = book.modify(oid, price=rng.randint(95, 105), qty=rng.randint(1, 10))
                except ValueError:
                    pass
                else:
                    expected += after.qty - before.qty
        assert resting_qty(book) == expected
        bid, ask = book.best_bid(), book.best_ask()
        assert bid is None or ask is None or bid < ask


@pytest.mark.parametrize("seed", range(20))
def test_book_never_crossed_and_quantity_conserved(seed):
    run_random_session(seed)


@pytest.mark.parametrize("seed", range(5))
def test_replay_reproduces_random_session(seed):
    rng = random.Random(seed)
    book = OrderBook()
    for oid in range(1, 201):
        book.add_limit(
            Order(
                id=oid,
                side=rng.choice(list(Side)),
                order_type=OrderType.LIMIT,
                price=rng.randint(95, 105),
                qty=rng.randint(1, 10),
                ts=oid,
            )
        )
    replayed = OrderBook.replay(book.events)
    assert replayed.depth(BIG) == book.depth(BIG)
