"""A trader that sends random orders at random times."""

import random
from itertools import accumulate

from .agent import Agent, MarketData, NewOrder, Request
from .model import Side, _require_int


class NoiseTrader(Agent):
    """Sends random limit and market orders as a Poisson process.

    rate is the expected number of orders per tick, so the gaps between
    arrivals are exponentially distributed. Each order is a market order with
    probability market_prob and a limit order otherwise. Side is a coin flip
    and quantity is uniform from 1 to max_qty.

    A limit price lies 0 to max_offset ticks away from the mid price of the
    latest market data, below it for a buy and above it for a sell. A distance
    of d ticks has a weight of (1 + d) ** -offset_exponent, so prices near the
    mid are the most common, and an exponent of 0 makes all distances equally
    likely. A mid between two ticks is rounded down for buys and up for sells.
    With one side empty the other side's best price stands in for the mid, and
    with no quotes at all it stays where it was, beginning at start_price.
    """

    def __init__(
        self,
        rng: random.Random,
        *,
        rate: float,
        start_price: int,
        market_prob: float = 0.2,
        max_offset: int = 5,
        offset_exponent: float = 1.5,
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
        if not offset_exponent >= 0:
            raise ValueError(f"offset_exponent must not be negative, got {offset_exponent}")
        if max_qty <= 0:
            raise ValueError(f"max_qty must be positive, got {max_qty}")
        self._rng = rng
        self._rate = rate
        self._market_prob = market_prob
        self._offsets = range(max_offset + 1)
        self._cum_weights = list(accumulate((1 + d) ** -offset_exponent for d in self._offsets))
        self._max_qty = max_qty
        self._buy_reference = start_price
        self._sell_reference = start_price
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
        """Update the reference prices. Never sends orders."""
        best = [levels[0].price for levels in (data.depth.bids, data.depth.asks) if levels]
        if best:
            self._buy_reference = sum(best) // len(best)
            self._sell_reference = -(-sum(best) // len(best))
        return []

    def _random_order(self) -> NewOrder:
        side = self._rng.choice((Side.BUY, Side.SELL))
        qty = self._rng.randint(1, self._max_qty)
        price = None
        if self._rng.random() >= self._market_prob:
            price = self._limit_price(side)
        ref = self._next_ref
        self._next_ref += 1
        return NewOrder(ref=ref, side=side, qty=qty, price=price)

    def _limit_price(self, side: Side) -> int:
        offset = self._rng.choices(self._offsets, cum_weights=self._cum_weights)[0]
        if side is Side.BUY:
            return max(1, self._buy_reference - offset)
        return self._sell_reference + offset
