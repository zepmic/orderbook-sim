from orderbook_sim.agent import Agent, CancelOrder, MarketData, NewOrder
from orderbook_sim.model import DepthSnapshot, PriceLevel, Side


class JoinBestBid(Agent):
    """Keeps one buy order at the best bid it has seen."""

    def __init__(self):
        self.price = None

    def on_market_data(self, data):
        if not data.depth.bids or data.depth.bids[0].price == self.price:
            return []
        requests = [] if self.price is None else [CancelOrder(ref=1)]
        self.price = data.depth.bids[0].price
        return requests + [NewOrder(ref=1, side=Side.BUY, qty=5, price=self.price)]


def market(ts, *bid_prices):
    bids = tuple(PriceLevel(price=price, qty=10) for price in bid_prices)
    return MarketData(ts=ts, depth=DepthSnapshot(bids=bids, asks=()))


def test_default_hooks_request_nothing():
    agent = Agent()
    assert agent.on_time(0) == []
    assert agent.on_market_data(market(0, 100)) == []


def test_agent_reacts_to_market_data():
    agent = JoinBestBid()
    assert agent.on_market_data(market(1)) == []
    assert agent.on_market_data(market(2, 100)) == [NewOrder(1, Side.BUY, 5, 100)]
    assert agent.on_market_data(market(3, 100)) == []
    assert agent.on_market_data(market(4, 101)) == [CancelOrder(1), NewOrder(1, Side.BUY, 5, 101)]


def test_agent_reacts_to_time():
    class SellEveryTenTicks(Agent):
        def on_time(self, now):
            return [NewOrder(ref=now, side=Side.SELL, qty=1)] if now % 10 == 0 else []

    agent = SellEveryTenTicks()
    assert agent.on_time(5) == []
    assert agent.on_time(10) == [NewOrder(ref=10, side=Side.SELL, qty=1, price=None)]
