import pytest

from orderbook_sim.events import OrderAdded, OrderCancelled, OrderModified, TradeExecuted
from orderbook_sim.model import Order, OrderType, Side
from orderbook_sim.orderbook import OrderBook


def limit(id, side, price, qty=1, ts=0):
    return Order(id=id, side=side, order_type=OrderType.LIMIT, price=price, qty=qty, ts=ts)


def market(id, side, qty=1, ts=0):
    return Order(id=id, side=side, order_type=OrderType.MARKET, price=None, qty=qty, ts=ts)


def test_new_book_has_empty_log():
    assert OrderBook().events == []


def test_add_logs_order_then_trades():
    book = OrderBook()
    sell = limit(1, Side.SELL, 100, qty=2)
    buy = limit(2, Side.BUY, 100, qty=2, ts=1)
    book.add_limit(sell)
    trades = book.add_limit(buy)
    assert book.events == [OrderAdded(sell), OrderAdded(buy), TradeExecuted(trades[0])]


def test_market_order_is_logged():
    book = OrderBook()
    order = market(1, Side.BUY)
    book.add_market(order)
    assert book.events == [OrderAdded(order)]


def test_cancel_and_modify_are_logged():
    book = OrderBook()
    book.add_limit(limit(1, Side.BUY, 100, qty=5))
    book.modify(1, qty=3)
    book.modify(1, price=99)
    book.cancel(1)
    assert book.events[1:] == [
        OrderModified(1, None, 3),
        OrderModified(1, 99, None),
        OrderCancelled(1),
    ]


def test_failed_actions_are_not_logged():
    book = OrderBook()
    with pytest.raises(KeyError):
        book.cancel(1)
    with pytest.raises(KeyError):
        book.modify(1, qty=2)
    with pytest.raises(ValueError):
        book.add_limit(market(2, Side.BUY))
    assert book.events == []


def test_replay_rebuilds_book_and_trades():
    book = OrderBook()
    book.add_limit(limit(1, Side.SELL, 101, qty=4, ts=1))
    book.add_limit(limit(2, Side.SELL, 102, qty=2, ts=2))
    book.add_limit(limit(3, Side.BUY, 99, qty=3, ts=3))
    book.add_limit(limit(4, Side.BUY, 98, qty=3, ts=4))
    book.modify(3, qty=2)
    book.modify(4, price=100)
    book.add_limit(limit(5, Side.BUY, 101, qty=1, ts=5))
    book.add_market(market(6, Side.SELL, qty=4, ts=6))
    book.cancel(2)

    copy = OrderBook.replay(book.events)

    assert copy.events == book.events
    assert copy.depth(10) == book.depth(10)
    assert copy.bids.level(100) == book.bids.level(100)
