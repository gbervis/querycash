CREATE OR REPLACE FUNCTION hire_employee(
    p_first_name varchar,
    p_last_name varchar,
    p_birth_date date,
    p_gender varchar,
    p_store_id bigint,
    p_role_id bigint,
    p_hire_datetime timestamp,
    p_contract_type varchar,
    p_annual_salary decimal,
    p_weekly_hours decimal
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_employee_id bigint;
    v_hire_date date;
BEGIN
    v_hire_date := p_hire_datetime::date;

    -- Validate that the store exists and is active.
    IF NOT EXISTS (
        SELECT 1
        FROM stores
        WHERE store_id = p_store_id
          AND is_active = true
    ) THEN
        RAISE EXCEPTION
            'Store % does not exist or is inactive',
            p_store_id;
    END IF;

    -- Validate that the employee role exists.
    IF NOT EXISTS (
        SELECT 1
        FROM employee_roles
        WHERE role_id = p_role_id
    ) THEN
        RAISE EXCEPTION
            'Employee role % does not exist',
            p_role_id;
    END IF;

    -- Validate contract data.
    IF p_annual_salary <= 0 THEN
        RAISE EXCEPTION
            'Annual salary must be greater than zero';
    END IF;

    IF p_weekly_hours <= 0 THEN
        RAISE EXCEPTION
            'Weekly hours must be greater than zero';
    END IF;

    -- Create the employee.
    INSERT INTO employees (
        first_name,
        last_name,
        birth_date,
        gender,
        store_id,
        role_id,
        hire_date,
        termination_date,
        is_active,
        created_at,
        created_by
    )
    VALUES (
        p_first_name,
        p_last_name,
        p_birth_date,
        p_gender,
        p_store_id,
        p_role_id,
        v_hire_date,
        NULL,
        true,
        p_hire_datetime,
        session_user
    )
    RETURNING employee_id
    INTO v_employee_id;

    -- Create the employee's initial contract.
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
        v_employee_id,
        p_role_id,
        p_contract_type,
        p_annual_salary,
        p_weekly_hours,
        v_hire_date,
        NULL,
        p_hire_datetime,
        session_user
    );

    RETURN v_employee_id;
END;
$$;


ALTER FUNCTION hire_employee(
    varchar,
    varchar,
    date,
    varchar,
    bigint,
    bigint,
    timestamp,
    varchar,
    decimal,
    decimal
)
OWNER TO synthetic_owner;
