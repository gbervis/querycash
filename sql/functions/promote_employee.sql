CREATE OR REPLACE FUNCTION promote_employee(
    p_employee_id bigint,
    p_new_role_id bigint,
    p_promotion_datetime timestamp,
    p_contract_type varchar,
    p_annual_salary decimal,
    p_weekly_hours decimal
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_current_role_id bigint;
    v_promotion_date date;
BEGIN
    v_promotion_date := p_promotion_datetime::date;

    -- Retrieve and lock the active employee.
    SELECT role_id
    INTO v_current_role_id
    FROM employees
    WHERE employee_id = p_employee_id
      AND is_active = true
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Employee % does not exist or is inactive',
            p_employee_id;
    END IF;

    -- Validate that the new role exists.
    IF NOT EXISTS (
        SELECT 1
        FROM employee_roles
        WHERE role_id = p_new_role_id
    ) THEN
        RAISE EXCEPTION
            'Employee role % does not exist',
            p_new_role_id;
    END IF;

    -- Prevent a promotion to the employee's current role.
    IF v_current_role_id = p_new_role_id THEN
        RAISE EXCEPTION
            'Employee % already has role %',
            p_employee_id,
            p_new_role_id;
    END IF;

    -- Validate the new contract data.
    IF p_annual_salary <= 0 THEN
        RAISE EXCEPTION
            'Annual salary must be greater than zero';
    END IF;

    IF p_weekly_hours <= 0 THEN
        RAISE EXCEPTION
            'Weekly hours must be greater than zero';
    END IF;

    -- Close the employee's current contract.
    UPDATE employment_contracts
    SET
        end_date = v_promotion_date,
        updated_at = p_promotion_datetime,
        updated_by = session_user
    WHERE employee_id = p_employee_id
      AND end_date IS NULL;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Employee % has no active employment contract',
            p_employee_id;
    END IF;

    -- Update the employee's current role.
    UPDATE employees
    SET
        role_id = p_new_role_id,
        updated_at = p_promotion_datetime,
        updated_by = session_user
    WHERE employee_id = p_employee_id;

    -- Create the new contract for the promoted role.
    INSERT INTO employment_contracts (
        employee_id,
        role_id,
        contract_type,
        annual_salary,
        weekly_hours,
        start_date,
        end_date,
        created_at,
        created_by
    )
    VALUES (
        p_employee_id,
        p_new_role_id,
        p_contract_type,
        p_annual_salary,
        p_weekly_hours,
        v_promotion_date,
        NULL,
        p_promotion_datetime,
        session_user
    );
END;
$$;


ALTER FUNCTION promote_employee(
    bigint,
    bigint,
    timestamp,
    varchar,
    decimal,
    decimal
)
OWNER TO synthetic_owner;
