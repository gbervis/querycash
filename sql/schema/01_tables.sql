CREATE TABLE brands (
    brand_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    brand_name varchar(100) NOT NULL UNIQUE,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE categories (
    category_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_name varchar(100) NOT NULL UNIQUE,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE employee_roles (
    role_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    role_name varchar(100) NOT NULL UNIQUE,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL
);

CREATE TABLE suppliers (
    supplier_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    supplier_name varchar(150) NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE stores (
    store_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    store_name varchar(100) NOT NULL,
    address varchar(200),
    city varchar(100),
    postal_code varchar(20),
    store_format varchar(100),
    opening_date date NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE products (
    product_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_name varchar(255) NOT NULL,
    brand_id bigint NOT NULL,
    category_id bigint NOT NULL,
    barcode varchar(20) UNIQUE,
    --package_quantity decimal(10,2),
    --package_unit varchar(20),
    package_size varchar(50),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE customers (
    customer_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    first_name varchar(100) NOT NULL,
    last_name varchar(150) NOT NULL,
    birth_date date,
    gender varchar(30),
    email varchar(150),
    phone varchar(30),
    city varchar(150),
    postal_code varchar(20),
    marketing_opt_in boolean NOT NULL DEFAULT false,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE employees (
    employee_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    first_name varchar(100) NOT NULL,
    last_name varchar(150) NOT NULL,
    birth_date date NOT NULL,
    gender varchar(30),
    store_id bigint NOT NULL,
    role_id bigint NOT NULL,
    hire_date date NOT NULL,
    termination_date date,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE employment_contracts (
    contract_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    employee_id bigint NOT NULL,
    role_id bigint NOT NULL,
    contract_type varchar(50) NOT NULL,
    annual_salary decimal(12,2) NOT NULL,
    weekly_hours decimal(5,2) NOT NULL,
    start_date date NOT NULL,
    end_date date,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE loyalty_cards (
    card_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id bigint NOT NULL,
    issued_at timestamp NOT NULL,
    expires_at timestamp,
    is_active boolean NOT NULL DEFAULT true,
    loyalty_tier varchar(150),
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE product_prices (
    product_price_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id bigint NOT NULL,
    price decimal(10,2) NOT NULL,
    valid_from timestamp NOT NULL,
    valid_to timestamp,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE product_suppliers (
    product_id bigint NOT NULL,
    supplier_id bigint NOT NULL,
    supplier_product_code varchar(50),
    unit_cost decimal(10,2) NOT NULL,
    valid_from timestamp NOT NULL,
    valid_to timestamp,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100),
    PRIMARY KEY (product_id, supplier_id, valid_from)
);

CREATE TABLE inventory (
    store_id bigint NOT NULL,
    product_id bigint NOT NULL,
    stock_on_hand decimal(12,3) NOT NULL DEFAULT 0,
    last_restock_date timestamp,
    aisle_location varchar(50),
    reorder_level decimal(12,3) NOT NULL DEFAULT 0,
    updated_at timestamp NOT NULL,
    PRIMARY KEY (store_id, product_id)
);

CREATE TABLE purchase_orders (
    purchase_order_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    supplier_id bigint NOT NULL,
    store_id bigint NOT NULL,
    order_date date NOT NULL,
    expected_delivery_date date,
    status varchar(20) NOT NULL,
    total_amount decimal(12,2) NOT NULL,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE purchase_order_items (
    purchase_order_id bigint NOT NULL,
    line_number integer NOT NULL,
    product_id bigint NOT NULL,
    quantity decimal(12,3) NOT NULL,
    unit_price decimal(10,2) NOT NULL,
    PRIMARY KEY (purchase_order_id, line_number)
);

CREATE TABLE goods_receipts (
    goods_receipt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    purchase_order_id bigint NOT NULL,
    receipt_datetime timestamp NOT NULL,
    created_at timestamp NOT NULL,
    created_by varchar(100) NOT NULL,
    updated_at timestamp,
    updated_by varchar(100)
);

CREATE TABLE goods_receipt_items (
    goods_receipt_id bigint NOT NULL,
    line_number integer NOT NULL,
    purchase_order_id bigint NOT NULL,
    purchase_order_line_number integer NOT NULL,
    quantity decimal(12,3) NOT NULL,
    PRIMARY KEY (goods_receipt_id, line_number)
);

CREATE TABLE sales (
    sale_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    store_id bigint NOT NULL,
    loyalty_card_id bigint,
    employee_id bigint NOT NULL,
    sale_datetime timestamp NOT NULL,
    total_amount decimal(12,2) NOT NULL,
    payment_method varchar(50) NOT NULL,
    created_at timestamp NOT NULL
);

CREATE TABLE sale_items (
    sale_id bigint NOT NULL,
    line_number integer NOT NULL,
    product_id bigint NOT NULL,
    quantity decimal(10,3) NOT NULL,
    unit_price decimal(10,2) NOT NULL,
    PRIMARY KEY (sale_id, line_number)
);

CREATE TABLE inventory_movements (
    movement_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    store_id bigint NOT NULL,
    product_id bigint NOT NULL,
    movement_type varchar(30) NOT NULL,
    quantity decimal(12,3) NOT NULL,
    movement_datetime timestamp NOT NULL,
    created_at timestamp NOT NULL
);

CREATE TABLE returns (
    return_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sale_id bigint NOT NULL,
    created_by_employee_id bigint NOT NULL,
    approved_by_employee_id bigint NOT NULL,
    return_datetime timestamp NOT NULL,
    total_amount decimal(12,2) NOT NULL,
    created_at timestamp NOT NULL
);

CREATE TABLE return_items (
    return_id bigint NOT NULL,
    line_number integer NOT NULL,
    sale_id bigint NOT NULL,
    sale_line_number integer NOT NULL,
    quantity decimal(12,3) NOT NULL,
    unit_price decimal(10,2) NOT NULL,
    return_reason varchar(50) NOT NULL,
    return_to_stock boolean NOT NULL,
    PRIMARY KEY (return_id, line_number)
);

-- Movements subtypes 
CREATE TABLE movement_sales (
    movement_id bigint PRIMARY KEY,
    sale_id bigint NOT NULL,
    line_number integer NOT NULL
);

CREATE TABLE movement_goods_receipts (
    movement_id bigint PRIMARY KEY,
    goods_receipt_id bigint NOT NULL,
    line_number integer NOT NULL
);

CREATE TABLE movement_returns (
    movement_id bigint PRIMARY KEY,
    return_id bigint NOT NULL,
    line_number integer NOT NULL
);

CREATE TABLE simulation_runs (
    run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at timestamp NOT NULL,
    finished_at timestamp,
    start_date date NOT NULL,
    target_end_date date NOT NULL,
    last_completed_date date,
    last_partial_datetime timestamp,
    status varchar(20) NOT NULL
);
