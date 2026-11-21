CREATE OR REPLACE FUNCTION update_simulation_checkpoint(
    p_run_id bigint,
    p_completed_date date
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    UPDATE simulation_runs
    SET last_completed_date = p_completed_date
    WHERE run_id = p_run_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Simulation run % does not exist',
            p_run_id;
    END IF;
END;
$$;

ALTER FUNCTION update_simulation_checkpoint(bigint, date)
OWNER TO synthetic_owner;
