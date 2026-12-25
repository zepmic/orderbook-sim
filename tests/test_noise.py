import random

import pytest

from orderbook_sim.agent import MarketData
from orderbook_sim.model import DepthSnapshot, PriceLevel, Side
from orderbook_sim.noise import NoiseTrader


def make_trader(seed=1, **kwargs):
    params = {"rate": 0.5, "start_price": 100} | kwargs
    return NoiseTrader(random.Random(seed), **params)


def market_data(bid=None, ask=None):
    bids = () if bid is None else (PriceLevel(bid, 1),)
    asks = () if ask is None else (PriceLevel(ask, 1),)
    return MarketData(ts=0, depth=DepthSnapshot(bids=bids, asks=asks))


def test_same_seed_gives_same_orders():
    assert make_trader(seed=7).on_time(200) == make_trader(seed=7).on_time(200)
    assert make_trader(seed=7).on_time(200) != make_trader(seed=8).on_time(200)


def test_orders_do_not_depend_on_how_often_time_is_reported():
    stepped = make_trader()
    orders = [order for now in range(201) for order in stepped.on_time(now)]
    assert orders == make_trader().on_time(200)


def test_each_arrival_is_sent_once():
    trader = make_trader()
    assert trader.on_time(100)
    assert trader.on_time(100) == []


def test_number_of_arrivals_follows_rate():
    trader = make_trader(rate=2.0)
    counts = [len(trader.on_time(now)) for now in range(1, 5001)]
    mean = sum(counts) / len(counts)
    variance = sum((c - mean) ** 2 for c in counts) / len(counts)
    assert mean == pytest.approx(2.0, rel=0.05)
    assert variance == pytest.approx(2.0, rel=0.1)


def test_orders_stay_within_bounds():
    orders = make_trader(max_offset=3, max_qty=4).on_time(2000)
    assert {o.side for o in orders} == {Side.BUY, Side.SELL}
    assert {o.qty for o in orders} == {1, 2, 3, 4}
    assert {o.price for o in orders if o.price is not None} == set(range(97, 104))
    assert [o.ref for o in orders] == list(range(1, len(orders) + 1))


def test_share_of_market_orders_follows_probability():
    orders = make_trader(market_prob=0.3).on_time(10_000)
    share = sum(o.price is None for o in orders) / len(orders)
    assert share == pytest.approx(0.3, abs=0.02)


@pytest.mark.parametrize("market_prob, is_market", [(0.0, False), (1.0, True)])
def test_only_one_order_type_at_the_extremes(market_prob, is_market):
    orders = make_trader(market_prob=market_prob).on_time(200)
    assert orders
    assert all((o.price is None) is is_market for o in orders)


def test_limit_price_never_drops_below_one():
    orders = make_trader(start_price=1, market_prob=0.0).on_time(200)
    assert {o.price for o in orders if o.side is Side.BUY} == {1}


def distance_shares(orders, mid):
    """Share of limit orders at each distance from mid, on the passive side."""
    distances = [mid - o.price if o.side is Side.BUY else o.price - mid for o in orders]
    return {d: distances.count(d) / len(distances) for d in set(distances)}


@pytest.mark.parametrize("exponent", [0.0, 1.0, 2.0])
def test_distance_from_mid_follows_power_law(exponent):
    trader = make_trader(market_prob=0.0, max_offset=3, offset_exponent=exponent)
    weights = [(1 + d) ** -exponent for d in range(4)]
    expected = {d: w / sum(weights) for d, w in enumerate(weights)}
    assert distance_shares(trader.on_time(40_000), 100) == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "bid, ask, expected",
    [
        (200, 204, (202, 202)),
        (200, 205, (202, 203)),
        (300, None, (300, 300)),
        (None, 400, (400, 400)),
        (None, None, (100, 100)),
    ],
)
def test_limit_price_follows_market_data(bid, ask, expected):
    trader = make_trader(market_prob=0.0, max_offset=0)
    assert trader.on_market_data(market_data(bid, ask)) == []
    buy, sell = expected
    prices = {(o.side, o.price) for o in trader.on_time(100)}
    assert prices == {(Side.BUY, buy), (Side.SELL, sell)}


@pytest.mark.parametrize(
    "kwargs",
    [
        {"rate": 0},
        {"rate": -1.0},
        {"market_prob": -0.1},
        {"market_prob": 1.1},
        {"start_price": 0},
        {"start_price": 1.5},
        {"max_offset": -1},
        {"offset_exponent": -0.5},
        {"offset_exponent": float("nan")},
        {"max_qty": 0},
    ],
)
def test_rejects_invalid_parameters(kwargs):
    with pytest.raises(ValueError):
        make_trader(**kwargs)
