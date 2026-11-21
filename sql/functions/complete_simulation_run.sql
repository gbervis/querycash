CREATE OR REPLACE FUNCTION complete_simulation_run(
    p_run_id bigint
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
BEGIN
    UPDATE simulation_runs
    SET
        status = 'completed',
        finished_at = CURRENT_TIMESTAMP
    WHERE run_id = p_run_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Simulation run % does not exist',
            p_run_id;
    END IF;
END;
$$;

ALTER FUNCTION complete_simulation_run(bigint)
OWNER TO synthetic_owner;
