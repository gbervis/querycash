CREATE OR REPLACE FUNCTION deactivate_customer(
    p_customer_id bigint,
    p_deactivated_at timestamp
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    UPDATE customers
    SET
        is_active = false,
        updated_at = p_deactivated_at,
        updated_by = session_user
    WHERE customer_id = p_customer_id
      AND is_active = true;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Active customer % not found',
            p_customer_id;
    END IF;

    UPDATE loyalty_cards
    SET
        is_active = false,
        updated_at = p_deactivated_at,
        updated_by = session_user
    WHERE customer_id = p_customer_id
      AND is_active = true;
END;
$$;
