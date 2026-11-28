from datetime import datetime
import random

from synthetic_database.simulation.live_runner import (
    schedule_initial_sales,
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