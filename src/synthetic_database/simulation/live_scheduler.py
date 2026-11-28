"""Probabilistic event scheduling for live simulation."""

import heapq
import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from synthetic_database.simulation.sales import (
    STORE_CLOSE_HOUR,
    STORE_OPEN_HOUR,
)

@dataclass(order=True, frozen=True)
class LiveEvent:
    """A business event scheduled to occur at a specific time."""

    scheduled_at: datetime
    event_type: str = field(compare=False)
    store_id: int | None = field(
        default=None,
        compare=False,
    )


class LiveEventQueue:
    """Priority queue containing scheduled live business events."""

    def __init__(self) -> None:
        self._events: list[LiveEvent] = []

    def push(self, event: LiveEvent) -> None:
        """Add an event to the queue."""
        heapq.heappush(self._events, event)

    def pop(self) -> LiveEvent:
        """Remove and return the next scheduled event."""
        if not self._events:
            raise IndexError("Live event queue is empty")

        return heapq.heappop(self._events)

    def peek(self) -> LiveEvent:
        """Return the next scheduled event without removing it."""
        if not self._events:
            raise IndexError("Live event queue is empty")

        return self._events[0]

    def __len__(self) -> int:
        return len(self._events)


def seconds_until_next_event(
    events_per_hour: float,
    rng: random.Random,
) -> float:
    """Generate the waiting time until the next event."""

    if events_per_hour <= 0:
        raise ValueError(
            "events_per_hour must be greater than zero"
        )

    rate_per_second = events_per_hour / 3600

    random_value = rng.random()

    return -math.log(1 - random_value) / rate_per_second


def schedule_next_event(
    event_type: str,
    current_datetime: datetime,
    events_per_hour: float,
    rng: random.Random,
    store_id: int | None = None,
) -> LiveEvent:
    """Schedule the next occurrence of a business event."""

    wait_seconds = seconds_until_next_event(
        events_per_hour=events_per_hour,
        rng=rng,
    )

    return LiveEvent(
        scheduled_at=(
            current_datetime
            + timedelta(seconds=wait_seconds)
        ),
        event_type=event_type,
        store_id=store_id,
    )

def get_next_sales_window(
    current_datetime: datetime,
) -> datetime:
    """Return the next datetime at which stores can generate sales."""

    current_date = current_datetime.date()

    if current_datetime.weekday() == 6:
        next_date = current_date + timedelta(days=1)

        return datetime.combine(
            next_date,
            datetime.min.time(),
        ).replace(hour=STORE_OPEN_HOUR)

    if current_datetime.hour < STORE_OPEN_HOUR:
        return current_datetime.replace(
            hour=STORE_OPEN_HOUR,
            minute=0,
            second=0,
            microsecond=0,
        )

    if current_datetime.hour < STORE_CLOSE_HOUR:
        return current_datetime

    next_date = current_date + timedelta(days=1)

    while next_date.weekday() == 6:
        next_date += timedelta(days=1)

    return datetime.combine(
        next_date,
        datetime.min.time(),
    ).replace(hour=STORE_OPEN_HOUR)

def is_valid_sales_datetime(
    event_datetime: datetime,
) -> bool:
    """Return whether sales activity is allowed at this datetime."""

    if event_datetime.weekday() == 6:
        return False

    return (
        STORE_OPEN_HOUR
        <= event_datetime.hour
        < STORE_CLOSE_HOUR
    )
