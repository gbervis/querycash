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

from synthetic_database.generators.employee_roles import (
    load_employee_roles,
)

from synthetic_database.generators.employees import (
    load_initial_employees,
)

from synthetic_database.generators.suppliers import (
    load_initial_suppliers,
)

from synthetic_database.generators.product_suppliers import (
    load_initial_product_suppliers,
)

from synthetic_database.generators.customers import (
    load_initial_customers,
)

from synthetic_database.generators.inventory import (
    load_initial_inventory,
)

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

    admin03_context = InitializationContext.create(
        start_datetime=config.start_datetime,
        random_seed=config.random_seed + 2,
    )

    product_supplier_context = InitializationContext.create(
        start_datetime=config.start_datetime,
        random_seed=config.random_seed + 3,
    )

    customer_context = InitializationContext.create(
        start_datetime=config.start_datetime,
        random_seed=config.random_seed + 4,
    )

    inventory_context = InitializationContext.create(
        start_datetime=config.start_datetime,
        random_seed=config.random_seed + 5,
    )

    print(f"Simulation start: {config.start_datetime}")
    print("Initializing database data...")

    with get_connection("admin01") as conn:
        brand_ids = load_brands(
            conn,
            admin01_context,
        )
        print(f"Loaded {len(brand_ids):,} brands.")

        category_ids = load_categories(
            conn,
            admin01_context,
        )
        print(f"Loaded {len(category_ids):,} categories.")

        product_ids = load_products(
            conn,
            admin01_context,
            brand_ids,
            category_ids,
        )
        print(f"Loaded {len(product_ids):,} products.")

    with get_connection("admin02") as conn:
        product_price_count = load_product_prices(
            conn,
            admin02_context,
            product_ids,
        )
        print(f"Loaded {product_price_count:,} product prices.")

        store_ids = load_initial_stores(
            conn,
            admin02_context,
            config.start_datetime,
        )
        print(f"Loaded {len(store_ids):,} stores.")

        role_ids = load_employee_roles(
            conn,
            admin02_context,
        )
        print(f"Loaded {len(role_ids):,} employee roles.")

    with get_connection("admin03") as conn:
        employee_count = load_initial_employees(
            conn,
            admin03_context,
            config.start_datetime,
            store_ids,
            role_ids,
        )
        print(
            f"Loaded {employee_count:,} employees "
            "and employment contracts."
        )

        supplier_ids = load_initial_suppliers(
            conn,
            admin03_context,
        )
        print(f"Loaded {len(supplier_ids):,} suppliers.")

    with get_connection("admin03") as conn:
        product_supplier_count = load_initial_product_suppliers(
            conn,
            product_supplier_context,
            supplier_ids,
        )
    print(
        f"Loaded {product_supplier_count:,} "
        "product-supplier relationships."
    )

    with get_connection("admin03") as conn:
        (
            customer_count,
            loyalty_card_count,
        ) = load_initial_customers(
            conn,
            customer_context,
            config.start_datetime,
        )
    print(f"Loaded {customer_count:,} customers.")
    print(f"Loaded {loyalty_card_count:,} loyalty cards.")

    with get_connection("admin02") as conn:
        inventory_count = load_initial_inventory(
            conn,
            inventory_context,
            store_ids,
        )
    print(f"Loaded {inventory_count:,} inventory records.")

    print(
        f"Initialization completed at: "
        f"{admin02_context.current_datetime}"
    )







if __name__ == "__main__":
    main()