"""Events recorded by the order book, one per action."""

from dataclasses import dataclass

from .model import Order, Trade


@dataclass(frozen=True)
class OrderAdded:
    """A limit or market order was submitted to the book."""

    order: Order


@dataclass(frozen=True)
class OrderCancelled:
    """A resting order was cancelled."""

    order_id: int


@dataclass(frozen=True)
class OrderModified:
    """A resting order was modified. None means the field was left unchanged."""

    order_id: int
    price: int | None = None
    qty: int | None = None


@dataclass(frozen=True)
class TradeExecuted:
    """Two orders were matched. Replay regenerates trades, so this is a record only."""

    trade: Trade


Event = OrderAdded | OrderCancelled | OrderModified | TradeExecuted
