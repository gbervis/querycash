from synthetic_database.db import get_connection
from synthetic_database.ingestion.bigbasket import load_brands
from synthetic_database.simulation_config import load_simulation_config


def main() -> None:
    config = load_simulation_config()

    print(f"Simulation start: {config.start_datetime}")
    print("Initializing database data...")

    with get_connection("admin01") as conn:
        brand_ids = load_brands(conn, config)

    print(f"Loaded {len(brand_ids):,} brands.")
    print("Database initialization completed.")


if __name__ == "__main__":
    main()