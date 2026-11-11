CREATE OR REPLACE FUNCTION terminate_employee(
    p_employee_id bigint,
    p_termination_datetime timestamp
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_termination_date date;
BEGIN
    v_termination_date := p_termination_datetime::date;

    -- Terminate the employee.
    UPDATE employees
    SET
        termination_date = v_termination_date,
        is_active = false,
        updated_at = p_termination_datetime,
        updated_by = session_user
    WHERE employee_id = p_employee_id
      AND is_active = true;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Employee % does not exist or is already inactive',
            p_employee_id;
    END IF;

    -- Close the employee's active contract.
    UPDATE employment_contracts
    SET
        end_date = v_termination_date,
        updated_at = p_termination_datetime,
        updated_by = session_user
    WHERE employee_id = p_employee_id
      AND end_date IS NULL;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Employee % has no active employment contract',
            p_employee_id;
    END IF;
END;
$$;


ALTER FUNCTION terminate_employee(bigint, timestamp)
OWNER TO synthetic_owner;
