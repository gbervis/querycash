CREATE OR REPLACE FUNCTION fail_abandoned_simulation_runs()
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_failed_count integer;
BEGIN
    UPDATE simulation_runs
    SET
        status = 'failed',
        finished_at = CURRENT_TIMESTAMP
    WHERE status = 'running';

    GET DIAGNOSTICS v_failed_count = ROW_COUNT;

    RETURN v_failed_count;
END;
$$;

ALTER FUNCTION fail_abandoned_simulation_runs()
OWNER TO synthetic_owner;
