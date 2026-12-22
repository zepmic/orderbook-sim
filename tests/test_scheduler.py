import pytest

from orderbook_sim.scheduler import EventQueue, SimClock


def make_queue(start: int = 0) -> tuple[EventQueue, list]:
    return EventQueue(SimClock(start)), []


def test_clock_moves_forward_only():
    clock = SimClock(5)
    clock.advance_to(5)
    clock.advance_to(8)
    assert clock.now == 8
    with pytest.raises(ValueError):
        clock.advance_to(7)
    assert clock.now == 8


@pytest.mark.parametrize("bad", [-1, 1.5, True])
def test_clock_rejects_bad_start(bad):
    with pytest.raises(ValueError):
        SimClock(bad)


def test_actions_run_in_time_order_and_see_their_time():
    queue, seen = make_queue()
    for time in (30, 10, 20):
        queue.schedule(time, lambda: seen.append(queue.clock.now))
    while queue.run_next():
        pass
    assert seen == [10, 20, 30]
    assert len(queue) == 0


def test_same_time_runs_in_scheduling_order():
    queue, seen = make_queue()
    for name in "abc":
        queue.schedule(1, lambda name=name: seen.append(name))
    queue.run_until(1)
    assert seen == ["a", "b", "c"]


def test_run_next_on_empty_queue():
    queue, _ = make_queue(3)
    assert queue.run_next() is False
    assert queue.clock.now == 3


def test_run_until_includes_end_and_keeps_later_actions():
    queue, seen = make_queue()
    for time in (5, 10, 11):
        queue.schedule(time, lambda time=time: seen.append(time))
    queue.run_until(10)
    assert seen == [5, 10]
    assert queue.clock.now == 10
    assert len(queue) == 1


def test_run_until_advances_clock_past_last_action():
    queue, _ = make_queue()
    queue.run_until(100)
    assert queue.clock.now == 100


def test_actions_can_schedule_further_actions():
    queue, seen = make_queue()

    def tick() -> None:
        seen.append(queue.clock.now)
        queue.schedule(queue.clock.now + 4, tick)

    queue.schedule(0, tick)
    queue.run_until(10)
    assert seen == [0, 4, 8]
    assert len(queue) == 1


@pytest.mark.parametrize("bad", [4, 6.0, True])
def test_schedule_rejects_past_and_non_int_times(bad):
    queue, _ = make_queue(5)
    with pytest.raises(ValueError):
        queue.schedule(bad, lambda: None)
    assert len(queue) == 0


def test_run_until_rejects_past_end():
    queue, _ = make_queue(5)
    with pytest.raises(ValueError):
        queue.run_until(4)
