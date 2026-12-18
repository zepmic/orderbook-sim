from decimal import Decimal

import pytest

from orderbook_sim.model import DepthSnapshot, Order, OrderType, PriceLevel, Side, Trade
from orderbook_sim.orderbook import OrderBook


def make_order(id, side, price, qty=1, ts=0):
    return Order(id=id, side=side, order_type=OrderType.LIMIT, price=price, qty=qty, ts=ts)


def make_market_order(id, side, qty=1, ts=0):
    return Order(id=id, side=side, order_type=OrderType.MARKET, price=None, qty=qty, ts=ts)


def test_add_limit_puts_buy_order_on_bids():
    book = OrderBook()
    order = make_order(1, Side.BUY, 100)
    book.add_limit(order)
    assert book.bids.level(100) == [order]
    assert len(book.asks) == 0


def test_add_limit_puts_sell_order_on_asks():
    book = OrderBook()
    order = make_order(1, Side.SELL, 100)
    book.add_limit(order)
    assert book.asks.level(100) == [order]
    assert len(book.bids) == 0


def test_add_limit_keeps_both_sides_independent():
    book = OrderBook()
    buy = make_order(1, Side.BUY, 99)
    sell = make_order(2, Side.SELL, 101)
    book.add_limit(buy)
    book.add_limit(sell)
    assert book.bids.best_price() == 99
    assert book.asks.best_price() == 101


def test_add_limit_rejects_market_order():
    book = OrderBook()
    market_order = Order(id=1, side=Side.BUY, order_type=OrderType.MARKET, price=None, qty=1, ts=0)
    with pytest.raises(ValueError):
        book.add_limit(market_order)


def test_add_limit_rejects_duplicate_id_across_sides():
    book = OrderBook()
    book.add_limit(make_order(1, Side.BUY, 100))
    with pytest.raises(ValueError):
        book.add_limit(make_order(1, Side.SELL, 101))


def test_best_bid_and_ask_reflect_top_of_book():
    book = OrderBook()
    book.add_limit(make_order(1, Side.BUY, 99))
    book.add_limit(make_order(2, Side.BUY, 100))
    book.add_limit(make_order(3, Side.SELL, 102))
    book.add_limit(make_order(4, Side.SELL, 101))
    assert book.best_bid() == 100
    assert book.best_ask() == 101


def test_best_bid_and_ask_are_none_on_empty_book():
    book = OrderBook()
    assert book.best_bid() is None
    assert book.best_ask() is None


def test_spread_and_mid_price():
    book = OrderBook()
    book.add_limit(make_order(1, Side.BUY, 99))
    book.add_limit(make_order(2, Side.SELL, 102))
    assert book.spread() == 3
    assert book.mid_price() == Decimal("100.5")


def test_spread_and_mid_price_are_none_when_one_side_is_empty():
    book = OrderBook()
    book.add_limit(make_order(1, Side.BUY, 99))
    assert book.spread() is None
    assert book.mid_price() is None


def test_crossing_order_does_not_rest():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 100, qty=5))
    trades = book.add_limit(make_order(2, Side.BUY, 100, qty=5))
    assert trades == [Trade(price=100, qty=5, taker_order_id=2, maker_order_id=1, ts=0)]
    assert len(book.asks) == 0
    assert len(book.bids) == 0


def test_non_crossing_order_rests_without_trades():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 101, qty=5))
    trades = book.add_limit(make_order(2, Side.BUY, 100, qty=5))
    assert trades == []
    assert book.bids.level(100)[0].id == 2
    assert book.asks.level(101)[0].id == 1


def test_taker_trades_at_maker_price_not_taker_price():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 98, qty=5))
    trades = book.add_limit(make_order(2, Side.BUY, 100, qty=5))
    assert trades[0].price == 98


def test_partial_fill_leaves_remainder_resting():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 100, qty=3))
    trades = book.add_limit(make_order(2, Side.BUY, 100, qty=5))
    assert trades == [Trade(price=100, qty=3, taker_order_id=2, maker_order_id=1, ts=0)]
    assert len(book.asks) == 0
    resting = book.bids.level(100)
    assert len(resting) == 1
    assert resting[0].id == 2
    assert resting[0].qty == 2


def test_maker_keeps_remaining_qty_when_taker_is_smaller():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 100, qty=5))
    trades = book.add_limit(make_order(2, Side.BUY, 100, qty=3))
    assert trades == [Trade(price=100, qty=3, taker_order_id=2, maker_order_id=1, ts=0)]
    assert len(book.bids) == 0
    resting = book.asks.level(100)
    assert len(resting) == 1
    assert resting[0].id == 1
    assert resting[0].qty == 2


def test_matching_respects_time_priority_at_same_price():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 100, qty=3, ts=0))
    book.add_limit(make_order(2, Side.SELL, 100, qty=3, ts=1))
    trades = book.add_limit(make_order(3, Side.BUY, 100, qty=3))
    assert trades == [Trade(price=100, qty=3, taker_order_id=3, maker_order_id=1, ts=0)]
    assert book.asks.level(100) == [make_order(2, Side.SELL, 100, qty=3, ts=1)]


def test_matching_respects_price_priority_across_levels():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 101, qty=5))
    book.add_limit(make_order(2, Side.SELL, 100, qty=5))
    trades = book.add_limit(make_order(3, Side.BUY, 101, qty=5))
    assert trades == [Trade(price=100, qty=5, taker_order_id=3, maker_order_id=2, ts=0)]
    assert book.asks.level(100) == []
    assert len(book.asks.level(101)) == 1


def test_order_can_sweep_multiple_price_levels():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 100, qty=3))
    book.add_limit(make_order(2, Side.SELL, 101, qty=4))
    trades = book.add_limit(make_order(3, Side.BUY, 101, qty=5))
    assert trades == [
        Trade(price=100, qty=3, taker_order_id=3, maker_order_id=1, ts=0),
        Trade(price=101, qty=2, taker_order_id=3, maker_order_id=2, ts=0),
    ]
    assert len(book.asks) == 1
    assert book.asks.level(101)[0].qty == 2
    assert len(book.bids) == 0


def test_partial_sweep_then_price_limit_rests_remainder_at_own_price():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 99, qty=2))
    book.add_limit(make_order(2, Side.SELL, 105, qty=10))
    trades = book.add_limit(make_order(3, Side.BUY, 100, qty=5))
    assert trades == [Trade(price=99, qty=2, taker_order_id=3, maker_order_id=1, ts=0)]
    assert book.asks.level(99) == []
    assert book.asks.level(105)[0].qty == 10
    resting = book.bids.level(100)
    assert len(resting) == 1
    assert resting[0].id == 3
    assert resting[0].qty == 3


def test_add_limit_rejects_duplicate_id_after_resting_as_maker():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 100, qty=3))
    book.add_limit(make_order(2, Side.BUY, 100, qty=1))
    with pytest.raises(ValueError):
        book.add_limit(make_order(1, Side.BUY, 100))


def test_add_market_matches_against_best_price():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 100, qty=5))
    trades = book.add_market(make_market_order(2, Side.BUY, qty=5))
    assert trades == [Trade(price=100, qty=5, taker_order_id=2, maker_order_id=1, ts=0)]
    assert len(book.asks) == 0


def test_add_market_sweeps_multiple_price_levels():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 100, qty=3))
    book.add_limit(make_order(2, Side.SELL, 101, qty=4))
    trades = book.add_market(make_market_order(3, Side.BUY, qty=5))
    assert trades == [
        Trade(price=100, qty=3, taker_order_id=3, maker_order_id=1, ts=0),
        Trade(price=101, qty=2, taker_order_id=3, maker_order_id=2, ts=0),
    ]
    assert book.asks.level(101)[0].qty == 2


def test_add_market_leaves_remainder_unfilled_without_resting():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 100, qty=2))
    trades = book.add_market(make_market_order(2, Side.BUY, qty=5))
    assert trades == [Trade(price=100, qty=2, taker_order_id=2, maker_order_id=1, ts=0)]
    assert len(book.asks) == 0
    assert len(book.bids) == 0


def test_add_market_returns_no_trades_against_empty_book():
    book = OrderBook()
    trades = book.add_market(make_market_order(1, Side.BUY, qty=5))
    assert trades == []
    assert len(book.bids) == 0


def test_add_market_sells_match_against_bids():
    book = OrderBook()
    book.add_limit(make_order(1, Side.BUY, 100, qty=5))
    trades = book.add_market(make_market_order(2, Side.SELL, qty=5))
    assert trades == [Trade(price=100, qty=5, taker_order_id=2, maker_order_id=1, ts=0)]
    assert len(book.bids) == 0


def test_add_market_rejects_limit_order():
    book = OrderBook()
    with pytest.raises(ValueError):
        book.add_market(make_order(1, Side.BUY, 100))


def test_cancel_removes_resting_buy_order():
    book = OrderBook()
    order = make_order(1, Side.BUY, 100)
    book.add_limit(order)
    cancelled = book.cancel(1)
    assert cancelled == order
    assert len(book.bids) == 0


def test_cancel_removes_resting_sell_order():
    book = OrderBook()
    order = make_order(1, Side.SELL, 100)
    book.add_limit(order)
    cancelled = book.cancel(1)
    assert cancelled == order
    assert len(book.asks) == 0


def test_cancel_unknown_order_raises():
    book = OrderBook()
    with pytest.raises(KeyError):
        book.cancel(1)


def test_cancel_already_cancelled_order_raises():
    book = OrderBook()
    book.add_limit(make_order(1, Side.BUY, 100))
    book.cancel(1)
    with pytest.raises(KeyError):
        book.cancel(1)


def test_cancelled_order_id_can_be_reused():
    book = OrderBook()
    book.add_limit(make_order(1, Side.BUY, 100))
    book.cancel(1)
    book.add_limit(make_order(1, Side.SELL, 101))
    assert book.asks.level(101)[0].id == 1


def test_cancel_after_partial_fill_removes_only_remaining_qty():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 100, qty=3))
    book.add_limit(make_order(2, Side.BUY, 100, qty=5))
    cancelled = book.cancel(2)
    assert cancelled.qty == 2
    assert len(book.bids) == 0


def test_cancel_does_not_affect_other_resting_orders_at_same_level():
    book = OrderBook()
    first = make_order(1, Side.BUY, 100)
    second = make_order(2, Side.BUY, 100)
    book.add_limit(first)
    book.add_limit(second)
    book.cancel(1)
    assert book.bids.level(100) == [second]


def test_modify_qty_reduction_keeps_priority():
    book = OrderBook()
    first = make_order(1, Side.BUY, 100, qty=5)
    second = make_order(2, Side.BUY, 100)
    book.add_limit(first)
    book.add_limit(second)
    modified = book.modify(1, qty=2)
    assert modified.qty == 2
    level = book.bids.level(100)
    assert level[0].id == 1
    assert level[0].qty == 2
    assert level[1] is second


def test_modify_qty_increase_loses_priority():
    book = OrderBook()
    first = make_order(1, Side.BUY, 100, qty=5)
    second = make_order(2, Side.BUY, 100)
    book.add_limit(first)
    book.add_limit(second)
    modified = book.modify(1, qty=6)
    assert modified.qty == 6
    level = book.bids.level(100)
    assert level[0] is second
    assert level[1].id == 1
    assert level[1].qty == 6


def test_modify_price_change_loses_priority():
    book = OrderBook()
    first = make_order(1, Side.BUY, 100)
    second = make_order(2, Side.BUY, 101)
    book.add_limit(first)
    book.add_limit(second)
    modified = book.modify(1, price=101)
    assert modified.price == 101
    assert book.bids.level(100) == []
    level = book.bids.level(101)
    assert level[0] is second
    assert level[1].id == 1


def test_modify_price_change_also_resets_priority_at_same_new_level():
    book = OrderBook()
    first = make_order(1, Side.SELL, 100)
    second = make_order(2, Side.SELL, 101)
    third = make_order(3, Side.SELL, 101)
    book.add_limit(first)
    book.add_limit(second)
    book.add_limit(third)
    book.modify(1, price=101)
    level = book.asks.level(101)
    assert [order.id for order in level] == [2, 3, 1]


def test_modify_without_changes_returns_order_unchanged():
    book = OrderBook()
    order = make_order(1, Side.BUY, 100, qty=5)
    book.add_limit(order)
    modified = book.modify(1)
    assert modified == order
    assert book.bids.level(100) == [order]


def test_modify_rejects_qty_reduction_to_zero():
    book = OrderBook()
    book.add_limit(make_order(1, Side.BUY, 100, qty=5))
    with pytest.raises(ValueError):
        book.modify(1, qty=0)


def test_modify_unknown_order_raises():
    book = OrderBook()
    with pytest.raises(KeyError):
        book.modify(1, qty=1)


def test_modify_sell_order_price_change_rests_on_asks():
    book = OrderBook()
    book.add_limit(make_order(1, Side.SELL, 100))
    modified = book.modify(1, price=102)
    assert modified.price == 102
    assert book.asks.level(100) == []
    assert book.asks.level(102) == [modified]


def test_depth_returns_top_n_levels_per_side_best_first():
    book = OrderBook()
    book.add_limit(make_order(1, Side.BUY, 99))
    book.add_limit(make_order(2, Side.BUY, 100))
    book.add_limit(make_order(3, Side.BUY, 98))
    book.add_limit(make_order(4, Side.SELL, 103))
    book.add_limit(make_order(5, Side.SELL, 101))
    book.add_limit(make_order(6, Side.SELL, 102))
    snapshot = book.depth(2)
    assert snapshot == DepthSnapshot(
        bids=(PriceLevel(price=100, qty=1), PriceLevel(price=99, qty=1)),
        asks=(PriceLevel(price=101, qty=1), PriceLevel(price=102, qty=1)),
    )


def test_depth_on_empty_book_has_no_levels():
    book = OrderBook()
    assert book.depth(5) == DepthSnapshot(bids=(), asks=())


def test_modify_to_crossing_price_is_rejected_and_leaves_book_unchanged():
    book = OrderBook()
    book.add_limit(Order(id=1, side=Side.SELL, order_type=OrderType.LIMIT, price=101, qty=1, ts=0))
    book.add_limit(Order(id=2, side=Side.BUY, order_type=OrderType.LIMIT, price=100, qty=1, ts=1))
    with pytest.raises(ValueError):
        book.modify(2, price=101)
    assert book.best_bid() == 100
    assert len(book.events) == 2
