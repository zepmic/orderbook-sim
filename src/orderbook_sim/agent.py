"""The interface simulated traders implement to react to time and market data."""

from dataclasses import dataclass

from .model import DepthSnapshot, Side, Trade


@dataclass(frozen=True)
class MarketData:
    """What an agent sees of the market at one point in time."""

    ts: int
    depth: DepthSnapshot
    trades: tuple[Trade, ...] = ()


@dataclass(frozen=True)
class NewOrder:
    """Request to submit an order. A price of None asks for a market order.

    ref is chosen by the agent and names the order in later requests, so the
    agent does not need to know the id the order gets on the book.
    """

    ref: int
    side: Side
    qty: int
    price: int | None = None


@dataclass(frozen=True)
class CancelOrder:
    """Request to cancel an order the same agent submitted under ref."""

    ref: int


Request = NewOrder | CancelOrder


class Agent:
    """Base class for simulated traders.

    Agents do not touch the book. Each hook returns the requests the agent
    wants to make, in order. Both hooks do nothing by default, so a subclass
    only overrides the ones it needs.
    """

    def on_time(self, now: int) -> list[Request]:
        """React to the simulation clock reaching now."""
        return []

    def on_market_data(self, data: MarketData) -> list[Request]:
        """React to a new view of the market."""
        return []
