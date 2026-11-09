CREATE OR REPLACE FUNCTION change_loyalty_tier(
    p_customer_id bigint,
    p_new_tier varchar(150),
    p_changed_at timestamp
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_current_tier varchar(150);
BEGIN
    SELECT loyalty_tier
    INTO v_current_tier
    FROM loyalty_cards
    WHERE customer_id = p_customer_id
      AND is_active = true;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Active loyalty card for customer % not found',
            p_customer_id;
    END IF;

    IF p_new_tier NOT IN ('Bronze', 'Silver', 'Gold') THEN
        RAISE EXCEPTION
            'Invalid loyalty tier: %',
            p_new_tier;
    END IF;

    -- Loyalty tiers can only move upwards.
    IF (
        CASE v_current_tier
            WHEN 'Bronze' THEN 1
            WHEN 'Silver' THEN 2
            WHEN 'Gold' THEN 3
        END
        >=
        CASE p_new_tier
            WHEN 'Bronze' THEN 1
            WHEN 'Silver' THEN 2
            WHEN 'Gold' THEN 3
        END
    ) THEN
        RETURN;
    END IF;

    UPDATE loyalty_cards
    SET loyalty_tier = p_new_tier,
        updated_at = p_changed_at,
        updated_by = session_user
    WHERE customer_id = p_customer_id
      AND is_active = true;
END;
$$;
