CREATE OR REPLACE FUNCTION change_supplier_cost(
    p_product_id bigint,
    p_supplier_id bigint,
    p_new_unit_cost numeric(10,2),
    p_effective_datetime timestamp
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_current_relationship product_suppliers%ROWTYPE;
BEGIN
    -- Validate new cost.
    IF p_new_unit_cost IS NULL
       OR p_new_unit_cost <= 0 THEN
        RAISE EXCEPTION
            'Supplier unit cost must be greater than zero';
    END IF;

    -- Retrieve and lock the active supplier relationship.
    SELECT *
    INTO v_current_relationship
    FROM product_suppliers
    WHERE product_id = p_product_id
      AND supplier_id = p_supplier_id
      AND valid_to IS NULL
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'No active supplier relationship found for product % and supplier %',
            p_product_id,
            p_supplier_id;
    END IF;

    -- The new version must start after the current one.
    IF p_effective_datetime <=
       v_current_relationship.valid_from THEN
        RAISE EXCEPTION
            'New supplier cost must become effective after the current version';
    END IF;

    -- Close current version.
    UPDATE product_suppliers
    SET
        valid_to = p_effective_datetime,
        updated_at = p_effective_datetime,
        updated_by = session_user
    WHERE product_id = p_product_id
      AND supplier_id = p_supplier_id
      AND valid_from =
          v_current_relationship.valid_from;

    -- Create new version.
    INSERT INTO product_suppliers (
        product_id,
        supplier_id,
        supplier_product_code,
        unit_cost,
        valid_from,
        valid_to,
        created_at,
        created_by
    )
    VALUES (
        v_current_relationship.product_id,
        v_current_relationship.supplier_id,
        v_current_relationship.supplier_product_code,
        p_new_unit_cost,
        p_effective_datetime,
        NULL,
        p_effective_datetime,
        session_user
    );
END;
$$;
