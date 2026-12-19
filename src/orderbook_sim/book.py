"""One side of the order book: resting limit orders grouped by price level."""

import heapq
from collections import deque
from dataclasses import replace

from .model import Order, OrderType, PriceLevel, Side


class BookSide:
    """Resting limit orders for one side, kept in FIFO queues per price level.

    Orders at the same price are matched in arrival order (time priority).
    The best price is the highest for a buy side and the lowest for a sell side.

    An id index gives direct access to the price level of a resting order,
    and a heap of price levels gives the best price without scanning. Heap
    entries of emptied levels are dropped lazily when they reach the top.
    """

    def __init__(self, side: Side) -> None:
        self.side = side
        self._levels: dict[int, deque[Order]] = {}
        self._price_of: dict[int, int] = {}
        self._heap: list[int] = []
        self._in_heap: set[int] = set()
        self._size = 0
        self._sign = -1 if side is Side.BUY else 1

    def _drop_level(self, price: int) -> None:
        """Delete an emptied price level; its heap entry is cleaned up lazily."""
        del self._levels[price]

    def add(self, order: Order) -> None:
        """Add a resting limit order to the back of its price level's queue."""
        if order.order_type is not OrderType.LIMIT:
            raise ValueError("only limit orders can rest on the book")
        if order.side is not self.side:
            raise ValueError(f"order side {order.side} does not match book side {self.side}")
        queue = self._levels.get(order.price)
        if queue is None:
            queue = self._levels[order.price] = deque()
            if order.price not in self._in_heap:
                heapq.heappush(self._heap, self._sign * order.price)
                self._in_heap.add(order.price)
        queue.append(order)
        self._price_of[order.id] = order.price
        self._size += 1

    def remove(self, order_id: int) -> Order:
        """Remove and return the resting order with the given id."""
        order = self.get(order_id)
        if order is None:
            raise KeyError(f"no resting order with id {order_id}")
        queue = self._levels[order.price]
        queue.remove(order)
        if not queue:
            self._drop_level(order.price)
        del self._price_of[order_id]
        self._size -= 1
        return order

    def get(self, order_id: int) -> Order | None:
        """Return the resting order with the given id without removing it, or None."""
        price = self._price_of.get(order_id)
        if price is None:
            return None
        return next(order for order in self._levels[price] if order.id == order_id)

    def reduce_qty(self, order_id: int, new_qty: int) -> Order:
        """Lower a resting order's quantity while keeping its place in the queue.

        Leaving the order at its existing position preserves its time
        priority among the other orders at the same price level. Raises
        KeyError if no resting order with the given id exists, and
        ValueError if new_qty is not strictly smaller than the order's
        current quantity.
        """
        price = self._price_of.get(order_id)
        if price is None:
            raise KeyError(f"no resting order with id {order_id}")
        queue = self._levels[price]
        for i, order in enumerate(queue):
            if order.id == order_id:
                if new_qty >= order.qty:
                    raise ValueError(f"new_qty {new_qty} is not a reduction from {order.qty}")
                queue[i] = replace(order, qty=new_qty)
                return queue[i]
        raise KeyError(f"no resting order with id {order_id}")  # pragma: no cover

    def best_price(self) -> int | None:
        """Return the best price on this side, or None if the side is empty."""
        while self._heap:
            price = self._sign * self._heap[0]
            if price in self._levels:
                return price
            heapq.heappop(self._heap)
            self._in_heap.discard(price)
        return None

    def peek(self) -> Order | None:
        """Return the order at the front of the best price level, or None if empty."""
        best = self.best_price()
        if best is None:
            return None
        return self._levels[best][0]

    def fill_front(self, qty: int) -> Order:
        """Reduce the order at the front of the best price level by qty.

        Removes the order once it is fully filled, otherwise keeps it at the
        front of its queue with the remaining quantity, preserving time
        priority. Returns the order as it was before the fill.
        """
        best = self.best_price()
        if best is None:
            raise KeyError("no resting orders to fill")
        queue = self._levels[best]
        front = queue[0]
        if qty > front.qty:
            raise ValueError(f"fill qty {qty} exceeds resting qty {front.qty}")
        if qty == front.qty:
            queue.popleft()
            del self._price_of[front.id]
            self._size -= 1
            if not queue:
                self._drop_level(best)
        else:
            queue[0] = replace(front, qty=front.qty - qty)
        return front

    def level(self, price: int) -> list[Order]:
        """Return the orders resting at a price level, in queue order."""
        return list(self._levels.get(price, ()))

    def top_levels(self, n: int) -> list[PriceLevel]:
        """Return the n best price levels with their total resting quantity.

        Levels are ordered best price first. If the side has fewer than n
        levels, all of them are returned.
        """
        if n <= 0:
            raise ValueError(f"n must be positive, got {n}")
        pick = heapq.nlargest if self.side is Side.BUY else heapq.nsmallest
        prices = pick(n, self._levels)
        return [
            PriceLevel(price=price, qty=sum(order.qty for order in self._levels[price]))
            for price in prices[:n]
        ]

    def __len__(self) -> int:
        return self._size
