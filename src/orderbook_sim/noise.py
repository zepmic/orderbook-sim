"""A trader that sends random orders at random times."""

import random

from .agent import Agent, MarketData, NewOrder, Request
from .model import Side, _require_int


class NoiseTrader(Agent):
    """Sends random limit and market orders as a Poisson process.

    rate is the expected number of orders per tick, so the gaps between
    arrivals are exponentially distributed. Each order is a market order with
    probability market_prob and a limit order otherwise. Side is a coin flip
    and quantity is uniform from 1 to max_qty.

    A limit price is uniform within max_offset ticks of the reference price,
    so it may cross the book. The reference is the mid price, rounded down, of
    the latest market data. With one side empty it is the other side's best
    price, and with no quotes at all it stays where it was, beginning at
    start_price.
    """

    def __init__(
        self,
        rng: random.Random,
        *,
        rate: float,
        start_price: int,
        market_prob: float = 0.2,
        max_offset: int = 5,
        max_qty: int = 10,
    ) -> None:
        _require_int("start_price", start_price)
        _require_int("max_offset", max_offset)
        _require_int("max_qty", max_qty)
        if not rate > 0:
            raise ValueError(f"rate must be positive, got {rate}")
        if not 0 <= market_prob <= 1:
            raise ValueError(f"market_prob must be between 0 and 1, got {market_prob}")
        if start_price <= 0:
            raise ValueError(f"start_price must be positive, got {start_price}")
        if max_offset < 0:
            raise ValueError(f"max_offset must not be negative, got {max_offset}")
        if max_qty <= 0:
            raise ValueError(f"max_qty must be positive, got {max_qty}")
        self._rng = rng
        self._rate = rate
        self._market_prob = market_prob
        self._max_offset = max_offset
        self._max_qty = max_qty
        self._reference = start_price
        self._next_arrival = rng.expovariate(rate)
        self._next_ref = 1

    def on_time(self, now: int) -> list[Request]:
        """Return one order for each arrival up to now not yet handled."""
        orders: list[Request] = []
        while self._next_arrival <= now:
            orders.append(self._random_order())
            self._next_arrival += self._rng.expovariate(self._rate)
        return orders

    def on_market_data(self, data: MarketData) -> list[Request]:
        """Update the reference price. Never sends orders."""
        best = [levels[0].price for levels in (data.depth.bids, data.depth.asks) if levels]
        if best:
            self._reference = sum(best) // len(best)
        return []

    def _random_order(self) -> NewOrder:
        side = self._rng.choice((Side.BUY, Side.SELL))
        qty = self._rng.randint(1, self._max_qty)
        price = None
        if self._rng.random() >= self._market_prob:
            offset = self._rng.randint(-self._max_offset, self._max_offset)
            price = max(1, self._reference + offset)
        ref = self._next_ref
        self._next_ref += 1
        return NewOrder(ref=ref, side=side, qty=qty, price=price)
