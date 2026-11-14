CREATE OR REPLACE FUNCTION create_store_inventory_item(
    p_store_id bigint,
    p_product_id bigint,
    p_stock_on_hand decimal(12,3),
    p_aisle_location varchar,
    p_reorder_level decimal(12,3),
    p_event_datetime timestamp
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    INSERT INTO inventory (
        store_id,
        product_id,
        stock_on_hand,
        last_restock_date,
        aisle_location,
        reorder_level,
        updated_at
    )
    VALUES (
        p_store_id,
        p_product_id,
        p_stock_on_hand,
        NULL,
        p_aisle_location,
        p_reorder_level,
        p_event_datetime
    );
END;
$$;

ALTER FUNCTION create_store_inventory_item(
    bigint,
    bigint,
    decimal,
    varchar,
    decimal,
    timestamp
)
OWNER TO synthetic_owner;

REVOKE EXECUTE ON FUNCTION create_store_inventory_item(
    bigint,
    bigint,
    decimal,
    varchar,
    decimal,
    timestamp
)
FROM PUBLIC;

GRANT EXECUTE ON FUNCTION create_store_inventory_item(
    bigint,
    bigint,
    decimal,
    varchar,
    decimal,
    timestamp
)
TO synthetic_business, synthetic_test;
