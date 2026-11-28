CREATE OR REPLACE FUNCTION update_partial_simulation_checkpoint(
    p_run_id bigint,
    p_completed_datetime timestamp
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    UPDATE simulation_runs
    SET last_partial_datetime = p_completed_datetime
    WHERE run_id = p_run_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Simulation run % does not exist',
            p_run_id;
    END IF;
END;
$$;

ALTER FUNCTION update_partial_simulation_checkpoint(bigint, timestamp)
OWNER TO synthetic_owner;
