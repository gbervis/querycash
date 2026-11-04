CREATE OR REPLACE FUNCTION create_purchase_order(
    p_supplier_id bigint,
    p_store_id bigint,
    p_order_date date,
    p_expected_delivery_date date,
    p_items jsonb
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_purchase_order_id bigint;
    v_line_number integer := 0;
    v_product_id bigint;
    v_quantity numeric(12,3);
    v_unit_price numeric(10,2);
    v_total_amount numeric(12,2) := 0;
    v_item jsonb;
BEGIN
    IF p_items IS NULL
       OR jsonb_typeof(p_items) <> 'array'
       OR jsonb_array_length(p_items) = 0 THEN
        RAISE EXCEPTION 'Purchase order must contain at least one item';
    END IF;

    IF p_expected_delivery_date IS NOT NULL
       AND p_expected_delivery_date < p_order_date THEN
        RAISE EXCEPTION 'Expected delivery date cannot be before order date';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM stores
        WHERE store_id = p_store_id
          AND is_active = true
    ) THEN
        RAISE EXCEPTION 'Store % does not exist or is inactive', p_store_id;
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM suppliers
        WHERE supplier_id = p_supplier_id
          AND is_active = true
    ) THEN
        RAISE EXCEPTION 'Supplier % does not exist or is inactive', p_supplier_id;
    END IF;

    INSERT INTO purchase_orders (
        supplier_id,
        store_id,
        order_date,
        expected_delivery_date,
        status,
        total_amount,
        created_at,
        created_by
    )
    VALUES (
        p_supplier_id,
        p_store_id,
        p_order_date,
        p_expected_delivery_date,
        'OPEN',
        0,
        p_order_date::timestamp,
        session_user
    )
    RETURNING purchase_order_id
    INTO v_purchase_order_id;

    FOR v_item IN
        SELECT value
        FROM jsonb_array_elements(p_items)
    LOOP
        v_line_number := v_line_number + 1;

        v_product_id := (v_item ->> 'product_id')::bigint;
        v_quantity := (v_item ->> 'quantity')::numeric(12,3);
        v_unit_price := (v_item ->> 'unit_price')::numeric(10,2);

        IF v_quantity IS NULL OR v_quantity <= 0 THEN
            RAISE EXCEPTION 'Invalid quantity for product %', v_product_id;
        END IF;

        IF v_unit_price IS NULL OR v_unit_price < 0 THEN
            RAISE EXCEPTION 'Invalid unit price for product %', v_product_id;
        END IF;

        IF NOT EXISTS (
            SELECT 1
            FROM product_suppliers
            WHERE product_id = v_product_id
              AND supplier_id = p_supplier_id
              AND valid_from <= p_order_date::timestamp
              AND (
                  valid_to IS NULL
                  OR valid_to > p_order_date::timestamp
              )
        ) THEN
            RAISE EXCEPTION
                'Product % is not supplied by supplier %',
                v_product_id,
                p_supplier_id;
        END IF;

        INSERT INTO purchase_order_items (
            purchase_order_id,
            line_number,
            product_id,
            quantity,
            unit_price
        )
        VALUES (
            v_purchase_order_id,
            v_line_number,
            v_product_id,
            v_quantity,
            v_unit_price
        );

        v_total_amount :=
            v_total_amount + ROUND(v_quantity * v_unit_price, 2);
    END LOOP;

    UPDATE purchase_orders
    SET total_amount = v_total_amount
    WHERE purchase_order_id = v_purchase_order_id;

    RETURN v_purchase_order_id;
END;
$$;