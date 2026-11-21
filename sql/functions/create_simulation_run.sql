CREATE OR REPLACE FUNCTION create_simulation_run(
    p_start_date date,
    p_target_end_date date
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_run_id bigint;
BEGIN
    INSERT INTO simulation_runs (
        started_at,
        start_date,
        target_end_date,
        status
    )
    VALUES (
        CURRENT_TIMESTAMP,
        p_start_date,
        p_target_end_date,
        'running'
    )
    RETURNING run_id INTO v_run_id;

    RETURN v_run_id;
END;
$$;

ALTER FUNCTION create_simulation_run(date, date)
OWNER TO synthetic_owner;
