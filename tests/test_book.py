import pytest

from orderbook_sim.book import BookSide
from orderbook_sim.model import Order, OrderType, PriceLevel, Side


def make_order(id, side, price, qty=1, ts=0):
    return Order(id=id, side=side, order_type=OrderType.LIMIT, price=price, qty=qty, ts=ts)


def test_empty_side_has_no_best_price_and_no_peek():
    side = BookSide(Side.BUY)
    assert side.best_price() is None
    assert side.peek() is None
    assert len(side) == 0


def test_buy_side_best_price_is_highest():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100))
    side.add(make_order(2, Side.BUY, 101))
    side.add(make_order(3, Side.BUY, 99))
    assert side.best_price() == 101


def test_sell_side_best_price_is_lowest():
    side = BookSide(Side.SELL)
    side.add(make_order(1, Side.SELL, 100))
    side.add(make_order(2, Side.SELL, 99))
    side.add(make_order(3, Side.SELL, 101))
    assert side.best_price() == 99


def test_orders_at_same_level_are_fifo():
    side = BookSide(Side.BUY)
    first = make_order(1, Side.BUY, 100, ts=0)
    second = make_order(2, Side.BUY, 100, ts=1)
    side.add(first)
    side.add(second)
    assert side.level(100) == [first, second]
    assert side.peek() is first


def test_remove_takes_order_out_of_its_level():
    side = BookSide(Side.BUY)
    first = make_order(1, Side.BUY, 100)
    second = make_order(2, Side.BUY, 100)
    side.add(first)
    side.add(second)
    removed = side.remove(1)
    assert removed is first
    assert side.level(100) == [second]


def test_remove_drops_level_once_empty():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100))
    side.remove(1)
    assert side.best_price() is None
    assert side.level(100) == []


def test_remove_unknown_order_raises():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100))
    with pytest.raises(KeyError):
        side.remove(999)


def test_add_rejects_market_order():
    side = BookSide(Side.BUY)
    market_order = Order(id=1, side=Side.BUY, order_type=OrderType.MARKET, price=None, qty=1, ts=0)
    with pytest.raises(ValueError):
        side.add(market_order)


def test_add_rejects_order_from_other_side():
    side = BookSide(Side.BUY)
    with pytest.raises(ValueError):
        side.add(make_order(1, Side.SELL, 100))


def test_len_counts_all_resting_orders_across_levels():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100))
    side.add(make_order(2, Side.BUY, 100))
    side.add(make_order(3, Side.BUY, 99))
    assert len(side) == 3


def test_fill_front_removes_order_once_fully_filled():
    side = BookSide(Side.BUY)
    first = make_order(1, Side.BUY, 100, qty=5)
    second = make_order(2, Side.BUY, 100)
    side.add(first)
    side.add(second)
    filled = side.fill_front(5)
    assert filled is first
    assert side.level(100) == [second]


def test_fill_front_keeps_order_at_front_when_partially_filled():
    side = BookSide(Side.BUY)
    first = make_order(1, Side.BUY, 100, qty=5)
    second = make_order(2, Side.BUY, 100)
    side.add(first)
    side.add(second)
    side.fill_front(2)
    remaining = side.level(100)
    assert remaining[0].id == 1
    assert remaining[0].qty == 3
    assert remaining[1] is second


def test_fill_front_drops_level_once_empty():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100, qty=2))
    side.fill_front(2)
    assert side.best_price() is None


def test_fill_front_rejects_qty_larger_than_resting_order():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100, qty=2))
    with pytest.raises(ValueError):
        side.fill_front(3)


def test_fill_front_raises_on_empty_side():
    side = BookSide(Side.BUY)
    with pytest.raises(KeyError):
        side.fill_front(1)


def test_get_returns_order_without_removing_it():
    side = BookSide(Side.BUY)
    order = make_order(1, Side.BUY, 100)
    side.add(order)
    assert side.get(1) is order
    assert side.level(100) == [order]


def test_get_returns_none_for_unknown_order():
    side = BookSide(Side.BUY)
    assert side.get(1) is None


def test_reduce_qty_lowers_qty_and_keeps_queue_position():
    side = BookSide(Side.BUY)
    first = make_order(1, Side.BUY, 100, qty=5)
    second = make_order(2, Side.BUY, 100)
    side.add(first)
    side.add(second)
    reduced = side.reduce_qty(1, 2)
    assert reduced.qty == 2
    assert side.level(100)[0].id == 1
    assert side.level(100)[0].qty == 2
    assert side.level(100)[1] is second


def test_reduce_qty_rejects_qty_increase():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100, qty=5))
    with pytest.raises(ValueError):
        side.reduce_qty(1, 6)


def test_reduce_qty_rejects_equal_qty():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100, qty=5))
    with pytest.raises(ValueError):
        side.reduce_qty(1, 5)


def test_reduce_qty_raises_on_unknown_order():
    side = BookSide(Side.BUY)
    with pytest.raises(KeyError):
        side.reduce_qty(1, 1)


def test_top_levels_orders_buy_side_from_highest_price():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100))
    side.add(make_order(2, Side.BUY, 102))
    side.add(make_order(3, Side.BUY, 101))
    assert side.top_levels(2) == [PriceLevel(price=102, qty=1), PriceLevel(price=101, qty=1)]


def test_top_levels_orders_sell_side_from_lowest_price():
    side = BookSide(Side.SELL)
    side.add(make_order(1, Side.SELL, 100))
    side.add(make_order(2, Side.SELL, 98))
    side.add(make_order(3, Side.SELL, 99))
    assert side.top_levels(2) == [PriceLevel(price=98, qty=1), PriceLevel(price=99, qty=1)]


def test_top_levels_aggregates_qty_at_each_price():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100, qty=3))
    side.add(make_order(2, Side.BUY, 100, qty=4))
    assert side.top_levels(5) == [PriceLevel(price=100, qty=7)]


def test_top_levels_returns_fewer_than_n_when_side_has_fewer_levels():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100))
    assert side.top_levels(5) == [PriceLevel(price=100, qty=1)]


def test_top_levels_returns_empty_list_on_empty_side():
    side = BookSide(Side.BUY)
    assert side.top_levels(5) == []


def test_top_levels_rejects_non_positive_n():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100))
    with pytest.raises(ValueError):
        side.top_levels(0)


def test_best_price_updates_after_best_level_is_emptied_and_refilled():
    side = BookSide(Side.BUY)
    side.add(make_order(1, Side.BUY, 100))
    side.add(make_order(2, Side.BUY, 102))
    side.remove(2)
    assert side.best_price() == 100
    side.add(make_order(3, Side.BUY, 102))
    side.add(make_order(4, Side.BUY, 102))
    assert side.best_price() == 102
    assert len(side) == 3


def test_len_and_get_track_fills_and_removals():
    side = BookSide(Side.SELL)
    side.add(make_order(1, Side.SELL, 100, qty=2))
    side.add(make_order(2, Side.SELL, 101))
    side.fill_front(2)
    assert len(side) == 1
    assert side.get(1) is None
    side.remove(2)
    assert len(side) == 0
    assert side.best_price() is None
    with pytest.raises(KeyError):
        side.remove(2)
