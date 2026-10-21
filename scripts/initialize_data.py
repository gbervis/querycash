from synthetic_database.db import get_connection
from synthetic_database.ingestion.bigbasket import (
    load_brands,
    load_categories,
    load_products,
    load_product_prices,
)

from synthetic_database.generators.stores import load_initial_stores

from synthetic_database.initialization import InitializationContext
from synthetic_database.simulation_config import load_simulation_config


def main() -> None:
    config = load_simulation_config()

    admin01_context = InitializationContext.create(
        start_datetime=config.start_datetime,
        random_seed=config.random_seed,
    )
    
    admin02_context = InitializationContext.create(
        start_datetime=config.start_datetime,
        random_seed=config.random_seed + 1,
    )

    print(f"Simulation start: {config.start_datetime}")
    print("Initializing database data...")

    with get_connection("admin01") as conn:
        brand_ids = load_brands(
            conn,
            admin01_context,
        )

        category_ids = load_categories(
            conn,
            admin01_context,
        )

        product_ids = load_products(
            conn,
            admin01_context,
            brand_ids,
            category_ids,
        )

    with get_connection("admin02") as conn:
        product_price_count = load_product_prices(
            conn,
            admin02_context,
            product_ids,
        )
        
        store_ids = load_initial_stores(
            conn,
            admin02_context,
            config.start_datetime,
        )

    print(f"Loaded {len(brand_ids):,} brands.")
    print(f"Loaded {len(category_ids):,} categories.")
    print(f"Loaded {len(product_ids):,} products.")
    print(f"Loaded {product_price_count:,} product prices.")
    print(f"Loaded {len(store_ids):,} stores.")
    print(
        f"Initialization completed at: "
        f"{admin02_context.current_datetime}"
    )


if __name__ == "__main__":
    main()