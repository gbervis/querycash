CREATE OR REPLACE FUNCTION change_product_price(
    p_product_id bigint,
    p_new_price numeric(10,2),
    p_effective_datetime timestamp
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_current_price product_prices%ROWTYPE;
BEGIN
    IF p_new_price IS NULL
       OR p_new_price <= 0 THEN
        RAISE EXCEPTION
            'Product price must be greater than zero';
    END IF;

    SELECT *
    INTO v_current_price
    FROM product_prices
    WHERE product_id = p_product_id
      AND valid_to IS NULL
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'No active price found for product %',
            p_product_id;
    END IF;

    IF p_effective_datetime <=
       v_current_price.valid_from THEN
        RAISE EXCEPTION
            'New product price must become effective after the current version';
    END IF;

    UPDATE product_prices
    SET
        valid_to = p_effective_datetime,
        updated_at = p_effective_datetime,
        updated_by = session_user
    WHERE product_price_id =
        v_current_price.product_price_id;

    INSERT INTO product_prices (
        product_id,
        price,
        valid_from,
        valid_to,
        created_at,
        created_by
    )
    VALUES (
        v_current_price.product_id,
        p_new_price,
        p_effective_datetime,
        NULL,
        p_effective_datetime,
        session_user
    );
END;
$$;