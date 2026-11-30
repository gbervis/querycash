"""Real-time business activity simulation."""

import random
from datetime import datetime
from time import sleep

import psycopg

from synthetic_database.simulation.customers import (
    simulate_customer_registration,
)
from synthetic_database.simulation.live_scheduler import (
    LiveEventQueue,
    get_next_sales_window,
    is_valid_sales_datetime,
    schedule_next_event,
)
from synthetic_database.simulation.sales import (
    SalesContext,
    get_live_sales_rate,
    load_sales_context,
    simulate_sale,
)

from synthetic_database.simulation.returns import (
    RETURN_RATE,
    find_live_return_candidates,
    simulate_return,
)


LIVE_CUSTOMER_REGISTRATION_RATES = {
    "small": 2.0,
    "medium": 5.0,
    "large": 10.0,
}


def load_live_stores(
    conn: psycopg.Connection,
    current_datetime: datetime,
) -> list[tuple[int, str]]:
    """Load stores available for live sales."""

    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                store_id,
                store_format
            FROM stores
            WHERE is_active = true
              AND opening_date <= %s
            ORDER BY store_id;
            """,
            (current_datetime.date(),),
        )

        return cursor.fetchall()


def schedule_initial_sales(
    queue: LiveEventQueue,
    stores: list[tuple[int, str]],
    current_datetime: datetime,
    scale: str,
    live_profile: str,
    rng: random.Random,
) -> None:
    """Schedule the first live sale for each active store."""

    for store_id, store_format in stores:
        rate = get_live_sales_rate(
            simulation_datetime=current_datetime,
            store_format=store_format,
            scale=scale,
            live_profile=live_profile,
        )

        if rate <= 0:
            continue

        event = schedule_next_event(
            event_type="sale",
            current_datetime=current_datetime,
            events_per_hour=rate,
            rng=rng,
            store_id=store_id,
        )

        if (
            live_profile == "continuous"
            or is_valid_sales_datetime(event.scheduled_at)
        ):
            queue.push(event)


def wait_for_next_sales_window(
    current_datetime: datetime,
) -> datetime:
    """Wait until the next valid sales window."""

    next_datetime = get_next_sales_window(
        current_datetime
    )

    wait_seconds = max(
        0.0,
        (
            next_datetime
            - datetime.now()
        ).total_seconds(),
    )

    if wait_seconds > 0:
        sleep(wait_seconds)

    return next_datetime


def get_live_customer_registration_rate(
    scale: str,
) -> float:
    """Return the hourly customer registration rate."""

    try:
        return LIVE_CUSTOMER_REGISTRATION_RATES[scale]
    except KeyError as exc:
        raise ValueError(
            f"Unsupported simulation scale: {scale}"
        ) from exc


def schedule_next_customer_registration(
    queue: LiveEventQueue,
    current_datetime: datetime,
    scale: str,
    live_profile: str,
    rng: random.Random,
) -> None:
    """Schedule the next live customer registration."""

    rate = get_live_customer_registration_rate(scale)

    event = schedule_next_event(
        event_type="customer",
        current_datetime=current_datetime,
        events_per_hour=rate,
        rng=rng,
    )

    if (
        live_profile == "continuous"
        or is_valid_sales_datetime(event.scheduled_at)
    ):
        queue.push(event)


def get_live_return_rate(
    current_datetime: datetime,
    store_format: str,
    scale: str,
    live_profile: str,
) -> float:
    """Return the hourly live return rate."""

    sales_rate = get_live_sales_rate(
        simulation_datetime=current_datetime,
        store_format=store_format,
        scale=scale,
        live_profile=live_profile,
    )

    return sales_rate * RETURN_RATE


def schedule_initial_returns(
    queue: LiveEventQueue,
    stores: list[tuple[int, str]],
    current_datetime: datetime,
    scale: str,
    live_profile: str,
    rng: random.Random,
) -> None:
    """Schedule the first live return for each active store."""

    for store_id, store_format in stores:
        rate = get_live_return_rate(
            current_datetime=current_datetime,
            store_format=store_format,
            scale=scale,
            live_profile=live_profile,
        )

        if rate <= 0:
            continue

        event = schedule_next_event(
            event_type="return",
            current_datetime=current_datetime,
            events_per_hour=rate,
            rng=rng,
            store_id=store_id,
        )

        if (
            live_profile == "continuous"
            or is_valid_sales_datetime(event.scheduled_at)
        ):
            queue.push(event)


def run_live_simulation(
    conn: psycopg.Connection,
    scale: str,
    random_seed: int,
    live_profile: str,
) -> None:
    """Generate live business events according to wall-clock time."""

    rng = random.Random(random_seed)
    queue = LiveEventQueue()

    current_datetime = datetime.now()

    stores = load_live_stores(
        conn=conn,
        current_datetime=current_datetime,
    )

    store_formats = dict(stores)

    sales_context: SalesContext = load_sales_context(
        conn=conn,
        simulation_date=current_datetime,
        store_ids=list(store_formats),
    )

    schedule_initial_sales(
        queue=queue,
        stores=stores,
        current_datetime=current_datetime,
        scale=scale,
        live_profile=live_profile,
        rng=rng,
    )

    schedule_initial_returns(
        queue=queue,
        stores=stores,
        current_datetime=current_datetime,
        scale=scale,
        live_profile=live_profile,
        rng=rng,
    )

    schedule_next_customer_registration(
        queue=queue,
        current_datetime=current_datetime,
        scale=scale,
        live_profile=live_profile,
        rng=rng,
    )

    try:
        while True:
            if len(queue) == 0:
                current_datetime = datetime.now()

                if live_profile == "realistic":
                    current_datetime = wait_for_next_sales_window(
                        current_datetime
                    )

                stores = load_live_stores(
                    conn=conn,
                    current_datetime=current_datetime,
                )

                store_formats = dict(stores)

                sales_context = load_sales_context(
                    conn=conn,
                    simulation_date=current_datetime,
                    store_ids=list(store_formats),
                )

                schedule_initial_sales(
                    queue=queue,
                    stores=stores,
                    current_datetime=current_datetime,
                    scale=scale,
                    live_profile=live_profile,
                    rng=rng,
                )

                schedule_initial_returns(
                    queue=queue,
                    stores=stores,
                    current_datetime=current_datetime,
                    scale=scale,
                    live_profile=live_profile,
                    rng=rng,
                )
    
                schedule_next_customer_registration(
                    queue=queue,
                    current_datetime=current_datetime,
                    scale=scale,
                    live_profile=live_profile,
                    rng=rng,
                )

                continue

            event = queue.pop()

            wait_seconds = max(
                0.0,
                (
                    event.scheduled_at
                    - datetime.now()
                ).total_seconds(),
            )

            sleep(wait_seconds)

            if event.event_type == "return":
                if event.store_id is None:
                    continue

                candidates = find_live_return_candidates(
                    conn=conn,
                    store_id=event.store_id,
                    current_datetime=event.scheduled_at,
                )

                if candidates:
                    sale_id = rng.choice(candidates)

                    created = simulate_return(
                        conn=conn,
                        sale_id=sale_id,
                        store_id=event.store_id,
                        return_datetime=event.scheduled_at,
                        rng=rng,
                    )

                    if created:
                        conn.commit()

                current_datetime = datetime.now()

                rate = get_live_return_rate(
                    current_datetime=current_datetime,
                    store_format=store_formats[event.store_id],
                    scale=scale,
                    live_profile=live_profile,
                )

                if rate > 0:
                    next_event = schedule_next_event(
                        event_type="return",
                        current_datetime=current_datetime,
                        events_per_hour=rate,
                        rng=rng,
                        store_id=event.store_id,
                    )

                    if (
                        live_profile == "continuous"
                        or is_valid_sales_datetime(
                            next_event.scheduled_at
                        )
                    ):
                        queue.push(next_event)

                continue

            if event.event_type == "customer":
                simulate_customer_registration(
                    conn=conn,
                    effective_datetime=event.scheduled_at,
                    rng=rng,
                )

                conn.commit()

                schedule_next_customer_registration(
                    queue=queue,
                    current_datetime=datetime.now(),
                    scale=scale,
                    live_profile=live_profile,
                    rng=rng,
                )

                continue

            if event.event_type != "sale":
                continue

            if event.store_id is None:
                continue

            simulate_sale(
                conn=conn,
                sale_datetime=event.scheduled_at,
                rng=rng,
                store_id=event.store_id,
                context=sales_context,
            )

            conn.commit()

            current_datetime = datetime.now()

            rate = get_live_sales_rate(
                simulation_datetime=current_datetime,
                store_format=store_formats[event.store_id],
                scale=scale,
                live_profile=live_profile,
            )

            if rate > 0:
                next_event = schedule_next_event(
                    event_type="sale",
                    current_datetime=current_datetime,
                    events_per_hour=rate,
                    rng=rng,
                    store_id=event.store_id,
                )

                if (
                    live_profile == "continuous"
                    or is_valid_sales_datetime(
                        next_event.scheduled_at
                    )
                ):
                    queue.push(next_event)

    except KeyboardInterrupt:
        print()
        print("Live simulation stopped.")
