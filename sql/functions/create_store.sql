CREATE OR REPLACE FUNCTION create_store(
    p_store_name varchar,
    p_address varchar,
    p_city varchar,
    p_postal_code varchar,
    p_store_format varchar,
    p_opening_date date,
    p_event_datetime timestamp
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_store_id bigint;
BEGIN
    IF p_store_name IS NULL OR btrim(p_store_name) = '' THEN
        RAISE EXCEPTION 'Store name cannot be empty';
    END IF;

    IF p_opening_date IS NULL THEN
        RAISE EXCEPTION 'Opening date cannot be null';
    END IF;

    IF p_event_datetime::date <> p_opening_date THEN
        RAISE EXCEPTION
            'Store must be created on its opening date';
    END IF;

    INSERT INTO stores (
        store_name,
        address,
        city,
        postal_code,
        store_format,
        opening_date,
        is_active,
        created_at,
        created_by
    )
    VALUES (
        p_store_name,
        p_address,
        p_city,
        p_postal_code,
        p_store_format,
        p_opening_date,
        true,
        p_event_datetime,
        session_user
    )
    RETURNING store_id
    INTO v_store_id;

    RETURN v_store_id;
END;
$$;

ALTER FUNCTION create_store(
    varchar,
    varchar,
    varchar,
    varchar,
    varchar,
    date,
    timestamp
)
OWNER TO synthetic_owner;

REVOKE EXECUTE ON FUNCTION create_store(
    varchar,
    varchar,
    varchar,
    varchar,
    varchar,
    date,
    timestamp
)
FROM PUBLIC, synthetic_business;

GRANT EXECUTE ON FUNCTION create_store(
    varchar,
    varchar,
    varchar,
    varchar,
    varchar,
    date,
    timestamp
)
TO synthetic_admin, synthetic_test;