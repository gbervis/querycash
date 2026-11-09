CREATE OR REPLACE FUNCTION register_customer(
    p_first_name varchar(100),
    p_last_name varchar(150),
    p_birth_date date,
    p_gender varchar(30),
    p_email varchar(150),
    p_phone varchar(30),
    p_city varchar(150),
    p_postal_code varchar(20),
    p_marketing_opt_in boolean,
    p_registered_at timestamp
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_customer_id bigint;
BEGIN
    INSERT INTO customers (
        first_name,
        last_name,
        birth_date,
        gender,
        email,
        phone,
        city,
        postal_code,
        marketing_opt_in,
        is_active,
        created_at,
        created_by
    )
    VALUES (
        p_first_name,
        p_last_name,
        p_birth_date,
        p_gender,
        p_email,
        p_phone,
        p_city,
        p_postal_code,
        p_marketing_opt_in,
        true,
        p_registered_at,
        session_user
    )
    RETURNING customer_id INTO v_customer_id;

    INSERT INTO loyalty_cards (
        customer_id,
        issued_at,
        expires_at,
        is_active,
        loyalty_tier,
        created_at,
        created_by
    )
    VALUES (
        v_customer_id,
        p_registered_at,
        NULL,
        true,
        'Bronze',
        p_registered_at,
        session_user
    );

    RETURN v_customer_id;
END;
$$;
