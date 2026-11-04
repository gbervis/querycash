CREATE OR REPLACE FUNCTION receive_goods(
    p_purchase_order_id bigint,
    p_receipt_datetime timestamp,
    p_items jsonb
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_goods_receipt_id bigint;
    v_store_id bigint;
    v_order_status varchar(20);

    v_receipt_line_number integer := 0;
    v_purchase_order_line_number integer;

    v_product_id bigint;
    v_quantity_received numeric(12,3);
    v_quantity_ordered numeric(12,3);
    v_quantity_previously_received numeric(12,3);
    v_quantity_remaining numeric(12,3);

    v_movement_id bigint;
    v_item jsonb;

    v_order_complete boolean;
BEGIN
    IF p_items IS NULL
       OR jsonb_typeof(p_items) <> 'array'
       OR jsonb_array_length(p_items) = 0 THEN
        RAISE EXCEPTION
            'Goods receipt must contain at least one item';
    END IF;

    SELECT
        store_id,
        status
    INTO
        v_store_id,
        v_order_status
    FROM purchase_orders
    WHERE purchase_order_id = p_purchase_order_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Purchase order % does not exist',
            p_purchase_order_id;
    END IF;

    IF v_order_status <> 'OPEN' THEN
        RAISE EXCEPTION
            'Purchase order % is not open',
            p_purchase_order_id;
    END IF;

    INSERT INTO goods_receipts (
        purchase_order_id,
        receipt_datetime,
        created_at,
        created_by
    )
    VALUES (
        p_purchase_order_id,
        p_receipt_datetime,
        p_receipt_datetime,
        session_user
    )
    RETURNING goods_receipt_id
    INTO v_goods_receipt_id;

    FOR v_item IN
        SELECT value
        FROM jsonb_array_elements(p_items)
    LOOP
        v_receipt_line_number :=
            v_receipt_line_number + 1;

        v_purchase_order_line_number :=
            (v_item ->> 'line_number')::integer;

        v_quantity_received :=
            (v_item ->> 'quantity')::numeric(12,3);

        IF v_purchase_order_line_number IS NULL THEN
            RAISE EXCEPTION
                'Purchase order line number is required';
        END IF;

        IF v_quantity_received IS NULL
           OR v_quantity_received <= 0 THEN
            RAISE EXCEPTION
                'Invalid received quantity for line %',
                v_purchase_order_line_number;
        END IF;

        SELECT
            product_id,
            quantity
        INTO
            v_product_id,
            v_quantity_ordered
        FROM purchase_order_items
        WHERE purchase_order_id = p_purchase_order_id
          AND line_number =
              v_purchase_order_line_number;

        IF NOT FOUND THEN
            RAISE EXCEPTION
                'Line % does not exist in purchase order %',
                v_purchase_order_line_number,
                p_purchase_order_id;
        END IF;

        SELECT
            COALESCE(SUM(gri.quantity), 0)
        INTO v_quantity_previously_received
        FROM goods_receipt_items AS gri
        WHERE gri.purchase_order_id =
              p_purchase_order_id
          AND gri.purchase_order_line_number =
              v_purchase_order_line_number;

        v_quantity_remaining :=
            v_quantity_ordered
            - v_quantity_previously_received;

        IF v_quantity_received > v_quantity_remaining THEN
            RAISE EXCEPTION
                'Received quantity exceeds remaining quantity for line %',
                v_purchase_order_line_number;
        END IF;

        INSERT INTO goods_receipt_items (
            goods_receipt_id,
            line_number,
            purchase_order_id,
            purchase_order_line_number,
            quantity
        )
        VALUES (
            v_goods_receipt_id,
            v_receipt_line_number,
            p_purchase_order_id,
            v_purchase_order_line_number,
            v_quantity_received
        );

        UPDATE inventory
        SET
            stock_on_hand =
                stock_on_hand + v_quantity_received,
            last_restock_date =
                p_receipt_datetime,
            updated_at =
                p_receipt_datetime
        WHERE store_id = v_store_id
          AND product_id = v_product_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION
                'Inventory record does not exist for store % and product %',
                v_store_id,
                v_product_id;
        END IF;

        INSERT INTO inventory_movements (
            store_id,
            product_id,
            movement_type,
            quantity,
            movement_datetime,
            created_at
        )
        VALUES (
            v_store_id,
            v_product_id,
            'RECEIPT',
            v_quantity_received,
            p_receipt_datetime,
            p_receipt_datetime
        )
        RETURNING movement_id
        INTO v_movement_id;

        INSERT INTO movement_goods_receipts (
            movement_id,
            goods_receipt_id,
            line_number
        )
        VALUES (
            v_movement_id,
            v_goods_receipt_id,
            v_receipt_line_number
        );
    END LOOP;

    SELECT NOT EXISTS (
        SELECT 1
        FROM purchase_order_items AS poi
        WHERE poi.purchase_order_id =
              p_purchase_order_id
          AND poi.quantity > (
              SELECT
                  COALESCE(SUM(gri.quantity), 0)
              FROM goods_receipt_items AS gri
              WHERE gri.purchase_order_id =
                    p_purchase_order_id
                AND gri.purchase_order_line_number =
                    poi.line_number
          )
    )
    INTO v_order_complete;

    IF v_order_complete THEN
        UPDATE purchase_orders
        SET
            status = 'RECEIVED',
            updated_at = p_receipt_datetime,
            updated_by = session_user
        WHERE purchase_order_id =
              p_purchase_order_id;
    END IF;

    RETURN v_goods_receipt_id;
END;
$$;