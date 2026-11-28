"""Unit tests for live event scheduling."""

import random
from datetime import datetime

import pytest

from synthetic_database.simulation.live_scheduler import (
    LiveEvent,
    LiveEventQueue,
    get_next_sales_window,
    schedule_next_event,
    seconds_until_next_event,
    is_valid_sales_datetime,
)

def test_seconds_until_next_event_is_positive() -> None:
    rng = random.Random(42)

    wait_seconds = seconds_until_next_event(
        events_per_hour=60,
        rng=rng,
    )

    assert wait_seconds > 0


def test_seconds_until_next_event_is_reproducible() -> None:
    first_rng = random.Random(42)
    second_rng = random.Random(42)

    first_wait = seconds_until_next_event(
        events_per_hour=60,
        rng=first_rng,
    )
    second_wait = seconds_until_next_event(
        events_per_hour=60,
        rng=second_rng,
    )

    assert first_wait == second_wait


def test_seconds_until_next_event_rejects_invalid_rate() -> None:
    rng = random.Random(42)

    with pytest.raises(
        ValueError,
        match="events_per_hour must be greater than zero",
    ):
        seconds_until_next_event(
            events_per_hour=0,
            rng=rng,
        )


def test_schedule_next_event_is_in_the_future() -> None:
    rng = random.Random(42)

    current_datetime = datetime(
        2026,
        11,
        28,
        12,
        0,
    )

    event = schedule_next_event(
        event_type="sale",
        current_datetime=current_datetime,
        events_per_hour=60,
        rng=rng,
    )

    assert event.event_type == "sale"
    assert event.scheduled_at > current_datetime

def test_live_event_queue_returns_earliest_event() -> None:
    queue = LiveEventQueue()

    queue.push(
        LiveEvent(
            scheduled_at=datetime(2026, 11, 28, 12, 30),
            event_type="sale",
            store_id=1,
        )
    )

    queue.push(
        LiveEvent(
            scheduled_at=datetime(2026, 11, 28, 12, 10),
            event_type="sale",
            store_id=2,
        )
    )

    queue.push(
        LiveEvent(
            scheduled_at=datetime(2026, 11, 28, 12, 20),
            event_type="sale",
            store_id=3,
        )
    )

    event = queue.pop()

    assert event.store_id == 2
    assert event.scheduled_at == datetime(
        2026,
        11,
        28,
        12,
        10,
    )


def test_live_event_queue_peek_does_not_remove_event() -> None:
    queue = LiveEventQueue()

    event = LiveEvent(
        scheduled_at=datetime(2026, 11, 28, 12, 10),
        event_type="sale",
        store_id=1,
    )

    queue.push(event)

    assert queue.peek() == event
    assert len(queue) == 1


def test_scheduled_event_preserves_store_id() -> None:
    rng = random.Random(42)

    event = schedule_next_event(
        event_type="sale",
        current_datetime=datetime(
            2026,
            11,
            28,
            12,
            0,
        ),
        events_per_hour=60,
        rng=rng,
        store_id=7,
    )

    assert event.store_id == 7

def test_sales_window_returns_same_time_during_open_hours() -> None:
    current_datetime = datetime(
        2026,
        11,
        27,
        15,
        37,
    )

    assert get_next_sales_window(
        current_datetime
    ) == current_datetime


def test_sales_window_waits_until_opening() -> None:
    current_datetime = datetime(
        2026,
        11,
        27,
        6,
        30,
    )

    assert get_next_sales_window(
        current_datetime
    ) == datetime(
        2026,
        11,
        27,
        8,
        0,
    )


def test_sales_window_moves_after_closing() -> None:
    current_datetime = datetime(
        2026,
        11,
        27,
        23,
        0,
    )

    assert get_next_sales_window(
        current_datetime
    ) == datetime(
        2026,
        11,
        28,
        8,
        0,
    )


def test_sales_window_skips_sunday() -> None:
    current_datetime = datetime(
        2026,
        11,
        29,
        12,
        0,
    )

    assert get_next_sales_window(
        current_datetime
    ) == datetime(
        2026,
        11,
        30,
        8,
        0,
    )


def test_sales_window_skips_sunday_after_saturday_closing() -> None:
    current_datetime = datetime(
        2026,
        11,
        28,
        23,
        0,
    )

    assert get_next_sales_window(
        current_datetime
    ) == datetime(
        2026,
        11,
        30,
        8,
        0,
    )

def test_sales_datetime_is_valid_during_open_hours() -> None:
    assert is_valid_sales_datetime(
        datetime(2026, 11, 27, 18, 30)
    )


def test_sales_datetime_is_invalid_after_closing() -> None:
    assert not is_valid_sales_datetime(
        datetime(2026, 11, 27, 22, 0)
    )


def test_sales_datetime_is_invalid_before_opening() -> None:
    assert not is_valid_sales_datetime(
        datetime(2026, 11, 27, 7, 59)
    )


def test_sales_datetime_is_invalid_on_sunday() -> None:
    assert not is_valid_sales_datetime(
        datetime(2026, 11, 29, 12, 0)
    )
