/*  Sale exists
   ↓
Return occurs after sale
   ↓
Creator = active employee of sale store
   ↓
Approver = active SUPERVISOR of sale store
   ↓
Sale line exists
   ↓
quantity returned ≤ quantity sold - previous returns
   ↓
historical sale price used
   ↓
return_to_stock?
   ├── TRUE  → inventory ↑ + RETURN movement
   └── FALSE → no inventory change
*/

CREATE OR REPLACE FUNCTION record_return(
    p_sale_id bigint,
    p_created_by_employee_id bigint,
    p_approved_by_employee_id bigint,
    p_return_datetime timestamp,
    p_items jsonb
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_return_id bigint;
    v_store_id bigint;
    v_sale_datetime timestamp;

    v_item jsonb;
    v_line_number integer := 0;

    v_sale_line_number integer;
    v_quantity numeric(12,3);
    v_sold_quantity numeric(12,3);
    v_previously_returned numeric(12,3);
    v_unit_price numeric(10,2);
    v_product_id bigint;

    v_return_reason varchar(50);
    v_return_to_stock boolean;

    v_total_amount numeric(12,2) := 0;
    v_movement_id bigint;
BEGIN
    /*
     * Validate the return payload.
     */
    IF p_items IS NULL
       OR jsonb_typeof(p_items) <> 'array'
       OR jsonb_array_length(p_items) = 0 THEN
        RAISE EXCEPTION
            'Return must contain at least one item';
    END IF;

    /*
     * Lock and retrieve the original sale.
     */
    SELECT
        store_id,
        sale_datetime
    INTO
        v_store_id,
        v_sale_datetime
    FROM sales
    WHERE sale_id = p_sale_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Sale % does not exist',
            p_sale_id;
    END IF;

    IF p_return_datetime < v_sale_datetime THEN
        RAISE EXCEPTION
            'Return datetime cannot be earlier than sale datetime';
    END IF;

    /*
     * The employee creating the return must be active
     * and belong to the store where the sale occurred.
     */
    IF NOT EXISTS (
        SELECT 1
        FROM employees
        WHERE employee_id = p_created_by_employee_id
          AND store_id = v_store_id
          AND is_active = true
    ) THEN
        RAISE EXCEPTION
            'Employee % cannot create a return for store %',
            p_created_by_employee_id,
            v_store_id;
    END IF;

    /*
     * The approving employee must be an active Supervisor
     * from the same store.
     */
    IF NOT EXISTS (
        SELECT 1
        FROM employees AS e
        JOIN employee_roles AS er
            ON er.role_id = e.role_id
        WHERE e.employee_id = p_approved_by_employee_id
          AND e.store_id = v_store_id
          AND e.is_active = true
          AND er.role_name = 'Supervisor'
    ) THEN
        RAISE EXCEPTION
            'Employee % is not an active Supervisor for store %',
            p_approved_by_employee_id,
            v_store_id;
    END IF;

    /*
     * Create the return header.
     * The total is calculated from the original sale prices.
     */
    INSERT INTO returns (
        sale_id,
        created_by_employee_id,
        approved_by_employee_id,
        return_datetime,
        total_amount,
        created_at
    )
    VALUES (
        p_sale_id,
        p_created_by_employee_id,
        p_approved_by_employee_id,
        p_return_datetime,
        0,
        p_return_datetime
    )
    RETURNING return_id
    INTO v_return_id;

    /*
     * Process each returned sale line.
     */
    FOR v_item IN
        SELECT value
        FROM jsonb_array_elements(p_items)
    LOOP
        v_line_number := v_line_number + 1;

        v_sale_line_number :=
            (v_item ->> 'sale_line_number')::integer;

        v_quantity :=
            (v_item ->> 'quantity')::numeric;

        v_return_reason :=
            v_item ->> 'return_reason';

        v_return_to_stock :=
            (v_item ->> 'return_to_stock')::boolean;

        IF v_sale_line_number IS NULL THEN
            RAISE EXCEPTION
                'sale_line_number is required';
        END IF;

        IF v_quantity IS NULL OR v_quantity <= 0 THEN
            RAISE EXCEPTION
                'Return quantity must be greater than zero';
        END IF;

        IF v_return_reason IS NULL
           OR btrim(v_return_reason) = '' THEN
            RAISE EXCEPTION
                'return_reason is required';
        END IF;

        IF v_return_to_stock IS NULL THEN
            RAISE EXCEPTION
                'return_to_stock is required';
        END IF;

        /*
         * Retrieve and lock the original sale line.
         */
        SELECT
            product_id,
            quantity,
            unit_price
        INTO
            v_product_id,
            v_sold_quantity,
            v_unit_price
        FROM sale_items
        WHERE sale_id = p_sale_id
          AND line_number = v_sale_line_number
        FOR UPDATE;

        IF NOT FOUND THEN
            RAISE EXCEPTION
                'Sale line % does not exist for sale %',
                v_sale_line_number,
                p_sale_id;
        END IF;

        /*
         * Determine how much of this line has already
         * been returned.
         */
        SELECT
            COALESCE(SUM(ri.quantity), 0)
        INTO v_previously_returned
        FROM return_items AS ri
        WHERE ri.sale_id = p_sale_id
          AND ri.sale_line_number = v_sale_line_number;

        IF (
            v_previously_returned
            + v_quantity
        ) > v_sold_quantity THEN
            RAISE EXCEPTION
                'Return quantity exceeds remaining quantity for sale % line %',
                p_sale_id,
                v_sale_line_number;
        END IF;

        /*
         * Create the return item using the historical
         * unit price from the original sale.
         */
        INSERT INTO return_items (
            return_id,
            line_number,
            sale_id,
            sale_line_number,
            quantity,
            unit_price,
            return_reason,
            return_to_stock
        )
        VALUES (
            v_return_id,
            v_line_number,
            p_sale_id,
            v_sale_line_number,
            v_quantity,
            v_unit_price,
            v_return_reason,
            v_return_to_stock
        );

        v_total_amount :=
            v_total_amount
            + (v_quantity * v_unit_price);

        /*
         * Only resellable returned products are restored
         * to inventory.
         */
        IF v_return_to_stock THEN
            UPDATE inventory
            SET
                stock_on_hand = stock_on_hand + v_quantity,
                updated_at = p_return_datetime
            WHERE store_id = v_store_id
              AND product_id = v_product_id;

            IF NOT FOUND THEN
                RAISE EXCEPTION
                    'Inventory does not exist for store % product %',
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
                'RETURN',
                v_quantity,
                p_return_datetime,
                p_return_datetime
            )
            RETURNING movement_id
            INTO v_movement_id;

            INSERT INTO movement_returns (
                movement_id,
                return_id,
                line_number
            )
            VALUES (
                v_movement_id,
                v_return_id,
                v_line_number
            );
        END IF;
    END LOOP;

    /*
     * Store the calculated refund amount.
     */
    UPDATE returns
    SET total_amount = v_total_amount
    WHERE return_id = v_return_id;

    RETURN v_return_id;
END;
$$;