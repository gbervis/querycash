from synthetic_database.db import get_connection
from synthetic_database.ingestion.bigbasket import (
    load_brands,
    load_categories,
    load_products,
)
from synthetic_database.initialization import InitializationContext
from synthetic_database.simulation_config import load_simulation_config


def main() -> None:
    config = load_simulation_config()

    context = InitializationContext.create(
        start_datetime=config.start_datetime,
        random_seed=config.random_seed,
    )

    print(f"Simulation start: {config.start_datetime}")
    print("Initializing database data...")

    with get_connection("admin01") as conn:
        brand_ids = load_brands(
            conn,
            context,
        )

        category_ids = load_categories(
            conn,
            context,
        )

        product_ids = load_products(
            conn,
            context,
            brand_ids,
            category_ids,
        )

    print(f"Loaded {len(brand_ids):,} brands.")
    print(f"Loaded {len(category_ids):,} categories.")
    print(f"Loaded {len(product_ids):,} products.")
    print(
        f"Initialization completed at: "
        f"{context.current_datetime}"
    )


if __name__ == "__main__":
    main()