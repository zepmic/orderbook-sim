"""Simulation clock and a time-ordered queue of scheduled actions."""

import heapq
from collections.abc import Callable
from itertools import count

from .model import _require_int

Action = Callable[[], None]


class SimClock:
    """Simulated time in integer ticks. It never moves backwards."""

    def __init__(self, start: int = 0) -> None:
        _require_int("start", start)
        if start < 0:
            raise ValueError(f"start must not be negative, got {start}")
        self._now = start

    @property
    def now(self) -> int:
        """The current simulation time."""
        return self._now

    def advance_to(self, time: int) -> None:
        """Move the clock forward to time. Staying at the current time is allowed."""
        _require_int("time", time)
        if time < self._now:
            raise ValueError(f"cannot move clock back from {self._now} to {time}")
        self._now = time


class EventQueue:
    """Actions waiting to run at a simulation time.

    Actions run in time order. Those due at the same time run in the order
    they were scheduled, so a run is reproducible.
    """

    def __init__(self, clock: SimClock) -> None:
        self.clock = clock
        self._heap: list[tuple[int, int, Action]] = []
        self._sequence = count()

    def schedule(self, time: int, action: Action) -> None:
        """Queue an action to run at time, which must not lie in the past."""
        _require_int("time", time)
        if time < self.clock.now:
            raise ValueError(f"cannot schedule at {time}, clock is at {self.clock.now}")
        heapq.heappush(self._heap, (time, next(self._sequence), action))

    def run_next(self) -> bool:
        """Advance the clock to the next action and run it.

        Returns False if the queue is empty.
        """
        if not self._heap:
            return False
        time, _, action = heapq.heappop(self._heap)
        self.clock.advance_to(time)
        action()
        return True

    def run_until(self, end: int) -> None:
        """Run all actions due up to and including end, then set the clock to end.

        Actions scheduled while running are included if they are due by end.
        """
        _require_int("end", end)
        if end < self.clock.now:
            raise ValueError(f"end {end} is before the current time {self.clock.now}")
        while self._heap and self._heap[0][0] <= end:
            self.run_next()
        self.clock.advance_to(end)

    def __len__(self) -> int:
        return len(self._heap)
