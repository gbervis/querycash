CREATE OR REPLACE FUNCTION record_sale(
    p_store_id bigint,
    p_loyalty_card_id bigint,
    p_employee_id bigint,
    p_sale_datetime timestamp,
    p_payment_method varchar,
    p_items jsonb
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_sale_id bigint;
    v_movement_id bigint;
    v_line_number integer := 0;

    v_product_id bigint;
    v_quantity decimal(10,3);
    v_unit_price decimal(10,2);

    v_total_amount decimal(12,2) := 0;
    v_item jsonb;
BEGIN

    -- Validate sale items.
    IF p_items IS NULL
       OR jsonb_typeof(p_items) <> 'array'
       OR jsonb_array_length(p_items) = 0 THEN
        RAISE EXCEPTION
            'Sale must contain at least one item';
    END IF;


    -- Validate store.
    IF NOT EXISTS (
        SELECT 1
        FROM stores
        WHERE store_id = p_store_id
          AND is_active = true
    ) THEN
        RAISE EXCEPTION
            'Store % does not exist or is inactive',
            p_store_id;
    END IF;


    -- Validate employee and store assignment.
    IF NOT EXISTS (
        SELECT 1
        FROM employees
        WHERE employee_id = p_employee_id
          AND store_id = p_store_id
          AND is_active = true
    ) THEN
        RAISE EXCEPTION
            'Employee % does not exist, is inactive, or is not assigned to store %',
            p_employee_id,
            p_store_id;
    END IF;


    -- Validate loyalty card when provided.
    IF p_loyalty_card_id IS NOT NULL
       AND NOT EXISTS (
            SELECT 1
            FROM loyalty_cards
            WHERE card_id = p_loyalty_card_id
              AND is_active = true
       ) THEN
        RAISE EXCEPTION
            'Loyalty card % does not exist or is inactive',
            p_loyalty_card_id;
    END IF;


    -- Create sale header.
    INSERT INTO sales (
        store_id,
        loyalty_card_id,
        employee_id,
        sale_datetime,
        total_amount,
        payment_method,
        created_at
    )
    VALUES (
        p_store_id,
        p_loyalty_card_id,
        p_employee_id,
        p_sale_datetime,
        0,
        p_payment_method,
        p_sale_datetime
    )
    RETURNING sale_id
    INTO v_sale_id;


    -- Process sale items.
    FOR v_item IN
        SELECT value
        FROM jsonb_array_elements(p_items)
    LOOP

        v_line_number := v_line_number + 1;

        v_product_id :=
            (v_item ->> 'product_id')::bigint;

        v_quantity :=
            (v_item ->> 'quantity')::decimal(10,3);


        -- Validate quantity.
        IF v_quantity IS NULL OR v_quantity <= 0 THEN
            RAISE EXCEPTION
                'Invalid quantity for product %',
                v_product_id;
        END IF;


        -- Get price valid at sale time.
        SELECT price
        INTO v_unit_price
        FROM product_prices
        WHERE product_id = v_product_id
          AND valid_from <= p_sale_datetime
          AND (
              valid_to IS NULL
              OR valid_to > p_sale_datetime
          )
        ORDER BY valid_from DESC
        LIMIT 1;


        IF v_unit_price IS NULL THEN
            RAISE EXCEPTION
                'No valid price found for product % at %',
                v_product_id,
                p_sale_datetime;
        END IF;


        -- Reduce inventory.
        UPDATE inventory
        SET
            stock_on_hand = stock_on_hand - v_quantity,
            updated_at = p_sale_datetime
        WHERE store_id = p_store_id
          AND product_id = v_product_id;


        IF NOT FOUND THEN
            RAISE EXCEPTION
                'Product % is not stocked at store %',
                v_product_id,
                p_store_id;
        END IF;


        -- Record sale item.
        INSERT INTO sale_items (
            sale_id,
            line_number,
            product_id,
            quantity,
            unit_price
        )
        VALUES (
            v_sale_id,
            v_line_number,
            v_product_id,
            v_quantity,
            v_unit_price
        );


        -- Record inventory movement.
        INSERT INTO inventory_movements (
            store_id,
            product_id,
            movement_type,
            quantity,
            movement_datetime,
            created_at
        )
        VALUES (
            p_store_id,
            v_product_id,
            'SALE',
            -v_quantity,
            p_sale_datetime,
            p_sale_datetime
        )
        RETURNING movement_id
        INTO v_movement_id;


        -- Link movement to sale item.
        INSERT INTO movement_sales (
            movement_id,
            sale_id,
            line_number
        )
        VALUES (
            v_movement_id,
            v_sale_id,
            v_line_number
        );


        -- Accumulate sale total.
        v_total_amount :=
            v_total_amount
            + ROUND(v_quantity * v_unit_price, 2);

    END LOOP;


    -- Store final sale total.
    UPDATE sales
    SET total_amount = v_total_amount
    WHERE sale_id = v_sale_id;


    RETURN v_sale_id;

END;
$$;