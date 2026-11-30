from datetime import datetime
import random

import pytest
from unittest.mock import MagicMock, patch

from synthetic_database.simulation.live_runner import (
    get_live_customer_registration_rate,
    get_live_return_rate,
    schedule_initial_returns,
    schedule_initial_sales,
    schedule_next_customer_registration,
    run_live_simulation,
)
from synthetic_database.simulation.live_scheduler import (
    LiveEventQueue,
)


def test_continuous_profile_schedules_sales_outside_business_hours() -> None:
    queue = LiveEventQueue()
    rng = random.Random(42)

    stores = [
        (1, "Medium Supermarket"),
    ]

    schedule_initial_sales(
        queue=queue,
        stores=stores,
        current_datetime=datetime(
            2026,
            11,
            28,
            2,
            30,
        ),
        scale="medium",
        live_profile="continuous",
        rng=rng,
    )

    assert len(queue) == 1


def test_realistic_profile_does_not_schedule_sales_outside_business_hours() -> None:
    queue = LiveEventQueue()
    rng = random.Random(42)

    stores = [
        (1, "Medium Supermarket"),
    ]

    schedule_initial_sales(
        queue=queue,
        stores=stores,
        current_datetime=datetime(
            2026,
            11,
            28,
            2,
            30,
        ),
        scale="medium",
        live_profile="realistic",
        rng=rng,
    )

    assert len(queue) == 0


def test_realistic_profile_schedules_sales_during_business_hours() -> None:
    queue = LiveEventQueue()
    rng = random.Random(42)

    stores = [
        (1, "Medium Supermarket"),
    ]

    schedule_initial_sales(
        queue=queue,
        stores=stores,
        current_datetime=datetime(
            2026,
            11,
            27,
            18,
            0,
        ),
        scale="medium",
        live_profile="realistic",
        rng=rng,
    )

    assert len(queue) == 1


def test_live_customer_registration_rate_depends_on_scale() -> None:
    assert get_live_customer_registration_rate("small") == 2.0
    assert get_live_customer_registration_rate("medium") == 5.0
    assert get_live_customer_registration_rate("large") == 10.0


def test_live_customer_registration_rate_rejects_invalid_scale() -> None:
    with pytest.raises(
        ValueError,
        match="Unsupported simulation scale",
    ):
        get_live_customer_registration_rate("enormous")


def test_continuous_profile_schedules_customer_outside_business_hours() -> None:
    queue = LiveEventQueue()
    rng = random.Random(42)

    schedule_next_customer_registration(
        queue=queue,
        current_datetime=datetime(
            2026,
            11,
            28,
            2,
            30,
        ),
        scale="medium",
        live_profile="continuous",
        rng=rng,
    )

    assert len(queue) == 1

    event = queue.peek()

    assert event.event_type == "customer"
    assert event.store_id is None
    assert event.scheduled_at > datetime(
        2026,
        11,
        28,
        2,
        30,
    )


def test_realistic_profile_does_not_schedule_customer_outside_business_hours() -> None:
    queue = LiveEventQueue()
    rng = random.Random(42)

    schedule_next_customer_registration(
        queue=queue,
        current_datetime=datetime(
            2026,
            11,
            28,
            2,
            30,
        ),
        scale="medium",
        live_profile="realistic",
        rng=rng,
    )

    assert len(queue) == 0


def test_realistic_profile_schedules_customer_during_business_hours() -> None:
    queue = LiveEventQueue()
    rng = random.Random(42)

    schedule_next_customer_registration(
        queue=queue,
        current_datetime=datetime(
            2026,
            11,
            27,
            18,
            0,
        ),
        scale="medium",
        live_profile="realistic",
        rng=rng,
    )

    assert len(queue) == 1

    event = queue.peek()

    assert event.event_type == "customer"
    assert event.store_id is None


def test_live_runner_processes_customer_event() -> None:
    conn = MagicMock()

    customer_datetime = datetime(
        2026,
        11,
        27,
        18,
        5,
    )

    customer_event = MagicMock()
    customer_event.event_type = "customer"
    customer_event.scheduled_at = customer_datetime
    customer_event.store_id = None

    queue = MagicMock()

    queue.__len__.return_value = 1
    queue.pop.side_effect = [
        customer_event,
        KeyboardInterrupt,
    ]

    with (
        patch(
            "synthetic_database.simulation.live_runner.LiveEventQueue",
            return_value=queue,
        ),
        patch(
            "synthetic_database.simulation.live_runner.load_live_stores",
            return_value=[],
        ),
        patch(
            "synthetic_database.simulation.live_runner.load_sales_context",
        ),
        patch(
            "synthetic_database.simulation.live_runner.schedule_initial_sales",
        ),
        patch(
            "synthetic_database.simulation.live_runner."
            "schedule_next_customer_registration",
        ) as schedule_customer,
        patch(
            "synthetic_database.simulation.live_runner."
            "simulate_customer_registration",
        ) as simulate_customer,
        patch(
            "synthetic_database.simulation.live_runner.sleep",
        ),
    ):
        run_live_simulation(
            conn=conn,
            scale="medium",
            random_seed=42,
            live_profile="continuous",
        )

    simulate_customer.assert_called_once()

    call = simulate_customer.call_args

    assert call.kwargs["conn"] is conn
    assert call.kwargs["effective_datetime"] == customer_datetime

    conn.commit.assert_called_once()

    assert schedule_customer.call_count == 2

def test_live_return_rate_is_based_on_sales_rate() -> None:
    current_datetime = datetime(
        2026,
        11,
        27,
        18,
        0,
    )

    return_rate = get_live_return_rate(
        current_datetime=current_datetime,
        store_format="Medium Supermarket",
        scale="medium",
        live_profile="realistic",
    )

    assert return_rate > 0


def test_continuous_profile_schedules_returns_outside_business_hours() -> None:
    queue = LiveEventQueue()
    rng = random.Random(42)
    stores = [(1, "Medium Supermarket")]

    schedule_initial_returns(
        queue=queue,
        stores=stores,
        current_datetime=datetime(
            2026,
            11,
            28,
            2,
            30,
        ),
        scale="medium",
        live_profile="continuous",
        rng=rng,
    )

    assert len(queue) == 1

    event = queue.peek()

    assert event.event_type == "return"
    assert event.store_id == 1


def test_realistic_profile_does_not_schedule_returns_outside_business_hours() -> None:
    queue = LiveEventQueue()
    rng = random.Random(42)
    stores = [(1, "Medium Supermarket")]

    schedule_initial_returns(
        queue=queue,
        stores=stores,
        current_datetime=datetime(
            2026,
            11,
            28,
            2,
            30,
        ),
        scale="medium",
        live_profile="realistic",
        rng=rng,
    )

    assert len(queue) == 0


def test_realistic_profile_schedules_returns_during_business_hours() -> None:
    queue = LiveEventQueue()
    rng = random.Random(42)
    stores = [(1, "Medium Supermarket")]

    schedule_initial_returns(
        queue=queue,
        stores=stores,
        current_datetime=datetime(
            2026,
            11,
            27,
            18,
            0,
        ),
        scale="medium",
        live_profile="realistic",
        rng=rng,
    )

    assert len(queue) == 1

    event = queue.peek()

    assert event.event_type == "return"
    assert event.store_id == 1

def test_live_runner_processes_return_event() -> None:
    conn = MagicMock()

    return_datetime = datetime(
        2026,
        11,
        27,
        18,
        5,
    )

    return_event = MagicMock()
    return_event.event_type = "return"
    return_event.scheduled_at = return_datetime
    return_event.store_id = 1

    queue = MagicMock()
    queue.__len__.return_value = 1
    queue.pop.side_effect = [
        return_event,
        KeyboardInterrupt,
    ]

    with (
        patch(
            "synthetic_database.simulation.live_runner.LiveEventQueue",
            return_value=queue,
        ),
        patch(
            "synthetic_database.simulation.live_runner.load_live_stores",
            return_value=[(1, "Medium Supermarket")],
        ),
        patch(
            "synthetic_database.simulation.live_runner.load_sales_context",
        ),
        patch(
            "synthetic_database.simulation.live_runner.schedule_initial_sales",
        ),
        patch(
            "synthetic_database.simulation.live_runner.schedule_initial_returns",
        ),
        patch(
            "synthetic_database.simulation.live_runner."
            "schedule_next_customer_registration",
        ),
        patch(
            "synthetic_database.simulation.live_runner."
            "find_live_return_candidates",
            return_value=[123],
        ),
        patch(
            "synthetic_database.simulation.live_runner.simulate_return",
            return_value=True,
        ) as simulate_return_mock,
        patch(
            "synthetic_database.simulation.live_runner.sleep",
        ),
    ):
        run_live_simulation(
            conn=conn,
            scale="medium",
            random_seed=42,
            live_profile="continuous",
        )

    simulate_return_mock.assert_called_once()

    call = simulate_return_mock.call_args

    assert call.kwargs["conn"] is conn
    assert call.kwargs["sale_id"] == 123
    assert call.kwargs["store_id"] == 1
    assert call.kwargs["return_datetime"] == return_datetime

    conn.commit.assert_called_once()

def test_live_runner_handles_return_without_candidates() -> None:
    conn = MagicMock()

    return_datetime = datetime(
        2026,
        11,
        27,
        18,
        5,
    )

    return_event = MagicMock()
    return_event.event_type = "return"
    return_event.scheduled_at = return_datetime
    return_event.store_id = 1

    queue = MagicMock()
    queue.__len__.return_value = 1
    queue.pop.side_effect = [
        return_event,
        KeyboardInterrupt,
    ]

    with (
        patch(
            "synthetic_database.simulation.live_runner.LiveEventQueue",
            return_value=queue,
        ),
        patch(
            "synthetic_database.simulation.live_runner.load_live_stores",
            return_value=[(1, "Medium Supermarket")],
        ),
        patch(
            "synthetic_database.simulation.live_runner.load_sales_context",
        ),
        patch(
            "synthetic_database.simulation.live_runner.schedule_initial_sales",
        ),
        patch(
            "synthetic_database.simulation.live_runner.schedule_initial_returns",
        ),
        patch(
            "synthetic_database.simulation.live_runner."
            "schedule_next_customer_registration",
        ),
        patch(
            "synthetic_database.simulation.live_runner."
            "find_live_return_candidates",
            return_value=[],
        ),
        patch(
            "synthetic_database.simulation.live_runner.simulate_return",
        ) as simulate_return_mock,
        patch(
            "synthetic_database.simulation.live_runner.sleep",
        ),
    ):
        run_live_simulation(
            conn=conn,
            scale="medium",
            random_seed=42,
            live_profile="continuous",
        )

    simulate_return_mock.assert_not_called()
    conn.commit.assert_not_called()

    queue.push.assert_called()
