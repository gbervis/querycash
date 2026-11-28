-- ============================================================
-- FOREIGN KEYS
-- ============================================================

-- Products
ALTER TABLE products
ADD CONSTRAINT fk_products_brand
FOREIGN KEY (brand_id)
REFERENCES brands (brand_id);

ALTER TABLE products
ADD CONSTRAINT fk_products_category
FOREIGN KEY (category_id)
REFERENCES categories (category_id);

-- ALTER TABLE products -- package quantity must be positive
-- ADD CONSTRAINT chk_products_package_quantity
-- CHECK (package_quantity IS NULL OR package_quantity > 0);

-- Customers and loyalty cards
ALTER TABLE loyalty_cards
ADD CONSTRAINT fk_loyalty_cards_customer
FOREIGN KEY (customer_id)
REFERENCES customers (customer_id);


-- Employees
ALTER TABLE employees
ADD CONSTRAINT fk_employees_store
FOREIGN KEY (store_id)
REFERENCES stores (store_id);

ALTER TABLE employees
ADD CONSTRAINT fk_employees_role
FOREIGN KEY (role_id)
REFERENCES employee_roles (role_id);

ALTER TABLE employees -- termination_date after hire_date
ADD CONSTRAINT chk_employees_dates
CHECK (
    termination_date IS NULL
    OR termination_date >= hire_date
);

-- Employment contracts
ALTER TABLE employment_contracts
ADD CONSTRAINT fk_employment_contracts_employee
FOREIGN KEY (employee_id)
REFERENCES employees (employee_id);

ALTER TABLE employment_contracts -- salary must be positive
ADD CONSTRAINT chk_employment_contracts_salary
CHECK (annual_salary >= 0);

ALTER TABLE employment_contracts -- weekly_hours must be positive
ADD CONSTRAINT chk_employment_contracts_weekly_hours
CHECK (weekly_hours > 0);

ALTER TABLE employment_contracts -- end_date after start_date
ADD CONSTRAINT chk_employment_contracts_dates
CHECK (
    end_date IS NULL
    OR end_date >= start_date
);

ALTER TABLE employment_contracts
ADD CONSTRAINT fk_employment_contracts_role
FOREIGN KEY (role_id)
REFERENCES employee_roles(role_id);

-- Product prices
ALTER TABLE product_prices
ADD CONSTRAINT fk_product_prices_product
FOREIGN KEY (product_id)
REFERENCES products (product_id);

ALTER TABLE product_prices -- price must be positive
ADD CONSTRAINT chk_product_prices_price
CHECK (price >= 0);

ALTER TABLE product_prices
ADD CONSTRAINT chk_product_prices_dates
CHECK (
    valid_to IS NULL
    OR valid_to > valid_from
);

-- Product suppliers
ALTER TABLE product_suppliers
ADD CONSTRAINT fk_product_suppliers_product
FOREIGN KEY (product_id)
REFERENCES products (product_id);

ALTER TABLE product_suppliers
ADD CONSTRAINT fk_product_suppliers_supplier
FOREIGN KEY (supplier_id)
REFERENCES suppliers (supplier_id);

ALTER TABLE product_suppliers
ADD CONSTRAINT chk_product_suppliers_dates
CHECK (
    valid_to IS NULL
    OR valid_to > valid_from
);


-- Inventory
ALTER TABLE inventory
ADD CONSTRAINT fk_inventory_store
FOREIGN KEY (store_id)
REFERENCES stores (store_id);

ALTER TABLE inventory
ADD CONSTRAINT fk_inventory_product
FOREIGN KEY (product_id)
REFERENCES products (product_id);

ALTER TABLE inventory -- reorder_level must be positive
ADD CONSTRAINT chk_inventory_reorder_level
CHECK (reorder_level >= 0);

-- ============================================================
-- SALES
-- ============================================================

ALTER TABLE sales
ADD CONSTRAINT fk_sales_loyalty_card
FOREIGN KEY (loyalty_card_id)
REFERENCES loyalty_cards (card_id);

ALTER TABLE sales
ADD CONSTRAINT fk_sales_store
FOREIGN KEY (store_id)
REFERENCES stores (store_id);

ALTER TABLE sales
ADD CONSTRAINT fk_sales_employee
FOREIGN KEY (employee_id)
REFERENCES employees (employee_id);

ALTER TABLE sales -- total_amount must be positive
ADD CONSTRAINT chk_sales_total_amount
CHECK (total_amount >= 0);

ALTER TABLE sale_items
ADD CONSTRAINT fk_sale_items_sale
FOREIGN KEY (sale_id)
REFERENCES sales (sale_id)
ON DELETE CASCADE;

ALTER TABLE sale_items
ADD CONSTRAINT fk_sale_items_product
FOREIGN KEY (product_id)
REFERENCES products (product_id);

ALTER TABLE sale_items -- quantity must be positive
ADD CONSTRAINT chk_sale_items_quantity
CHECK (quantity > 0);

ALTER TABLE sale_items -- unit_price must be positive
ADD CONSTRAINT chk_sale_items_unit_price
CHECK (unit_price >= 0);

-- loyalty_cards
ALTER TABLE loyalty_cards
ADD CONSTRAINT chk_loyalty_cards_dates
CHECK (
    expires_at IS NULL
    OR expires_at > issued_at
);

-- ============================================================
-- PURCHASE ORDERS
-- ============================================================

ALTER TABLE purchase_orders
ADD CONSTRAINT fk_purchase_orders_supplier
FOREIGN KEY (supplier_id)
REFERENCES suppliers (supplier_id);

ALTER TABLE purchase_orders
ADD CONSTRAINT fk_purchase_orders_store
FOREIGN KEY (store_id)
REFERENCES stores (store_id);

ALTER TABLE purchase_orders -- total_amount must be positive
ADD CONSTRAINT chk_purchase_orders_total_amount
CHECK (total_amount >= 0);

ALTER TABLE purchase_orders -- expected_delivery_date after order_date
ADD CONSTRAINT chk_purchase_orders_delivery_date
CHECK (
    expected_delivery_date IS NULL
    OR expected_delivery_date >= order_date
);

ALTER TABLE purchase_order_items
ADD CONSTRAINT fk_purchase_order_items_order
FOREIGN KEY (purchase_order_id)
REFERENCES purchase_orders (purchase_order_id);

ALTER TABLE purchase_order_items
ADD CONSTRAINT fk_purchase_order_items_product
FOREIGN KEY (product_id)
REFERENCES products (product_id);

ALTER TABLE purchase_order_items -- quantity must be positive
ADD CONSTRAINT chk_purchase_order_items_quantity
CHECK (quantity > 0);

ALTER TABLE purchase_order_items -- unit_price must be positive
ADD CONSTRAINT chk_purchase_order_items_unit_price
CHECK (unit_price >= 0);

-- ============================================================
-- GOODS RECEIPTS
-- ============================================================

ALTER TABLE goods_receipts
ADD CONSTRAINT uq_goods_receipts_id_purchase_order
UNIQUE (goods_receipt_id, purchase_order_id);

ALTER TABLE goods_receipts
ADD CONSTRAINT fk_goods_receipts_purchase_order
FOREIGN KEY (purchase_order_id)
REFERENCES purchase_orders (purchase_order_id);

ALTER TABLE goods_receipt_items
ADD CONSTRAINT fk_goods_receipt_items_receipt
FOREIGN KEY (
    goods_receipt_id,
    purchase_order_id
)
REFERENCES goods_receipts (
    goods_receipt_id,
    purchase_order_id
);

ALTER TABLE goods_receipt_items
ADD CONSTRAINT fk_goods_receipt_items_purchase_order_item
FOREIGN KEY (
    purchase_order_id,
    purchase_order_line_number
)
REFERENCES purchase_order_items (
    purchase_order_id,
    line_number
);

ALTER TABLE goods_receipt_items -- quantity must be positive
ADD CONSTRAINT chk_goods_receipt_items_quantity
CHECK (quantity > 0);

-- ============================================================
-- RETURNS
-- ============================================================

ALTER TABLE returns
ADD CONSTRAINT uq_returns_id_sale
UNIQUE (return_id, sale_id);

ALTER TABLE returns
ADD CONSTRAINT fk_returns_sale
FOREIGN KEY (sale_id)
REFERENCES sales (sale_id);

ALTER TABLE returns
ADD CONSTRAINT fk_returns_created_by_employee
FOREIGN KEY (created_by_employee_id)
REFERENCES employees (employee_id);

ALTER TABLE returns -- total_amount must be positive
ADD CONSTRAINT chk_returns_total_amount
CHECK (total_amount >= 0);

ALTER TABLE returns
ADD CONSTRAINT fk_returns_approved_by_employee
FOREIGN KEY (approved_by_employee_id)
REFERENCES employees (employee_id);

ALTER TABLE return_items
ADD CONSTRAINT fk_return_items_return
FOREIGN KEY (
    return_id,
    sale_id
)
REFERENCES returns (
    return_id,
    sale_id
);

ALTER TABLE return_items
ADD CONSTRAINT fk_return_items_sale_item
FOREIGN KEY (
    sale_id,
    sale_line_number
)
REFERENCES sale_items (
    sale_id,
    line_number
);

ALTER TABLE return_items -- quantity must be positive
ADD CONSTRAINT chk_return_items_quantity
CHECK (quantity > 0);

ALTER TABLE return_items -- unit_prices must be positive
ADD CONSTRAINT chk_return_items_unit_price
CHECK (unit_price >= 0);

-- ============================================================
-- INVENTORY MOVEMENTS
-- ============================================================

ALTER TABLE inventory_movements
ADD CONSTRAINT fk_inventory_movements_store
FOREIGN KEY (store_id)
REFERENCES stores (store_id);

ALTER TABLE inventory_movements
ADD CONSTRAINT fk_inventory_movements_product
FOREIGN KEY (product_id)
REFERENCES products (product_id);

ALTER TABLE inventory_movements -- quantity must be positive
ADD CONSTRAINT chk_inventory_movements_quantity
CHECK (quantity <> 0);

ALTER TABLE inventory_movements
ADD CONSTRAINT chk_inventory_movements_type
CHECK (
    movement_type IN ('SALE', 'RECEIPT', 'RETURN')
);

ALTER TABLE inventory_movements
ADD CONSTRAINT chk_inventory_movements_sign
CHECK (
    (movement_type = 'SALE' AND quantity < 0)
    OR
    (movement_type IN ('RECEIPT', 'RETURN') AND quantity > 0)
);

-- Sale movements

ALTER TABLE movement_sales
ADD CONSTRAINT fk_movement_sales_movement
FOREIGN KEY (movement_id)
REFERENCES inventory_movements (movement_id)
ON DELETE CASCADE;

ALTER TABLE movement_sales
ADD CONSTRAINT fk_movement_sales_sale_item
FOREIGN KEY (
    sale_id,
    line_number
)
REFERENCES sale_items (
    sale_id,
    line_number
)
ON DELETE CASCADE;


-- Goods receipt movements

ALTER TABLE movement_goods_receipts
ADD CONSTRAINT fk_movement_goods_receipts_movement
FOREIGN KEY (movement_id)
REFERENCES inventory_movements (movement_id)
ON DELETE CASCADE;

ALTER TABLE movement_goods_receipts
ADD CONSTRAINT fk_movement_goods_receipts_item
FOREIGN KEY (
    goods_receipt_id,
    line_number
)
REFERENCES goods_receipt_items (
    goods_receipt_id,
    line_number
)
ON DELETE CASCADE;


-- Return movements

ALTER TABLE movement_returns
ADD CONSTRAINT fk_movement_returns_movement
FOREIGN KEY (movement_id)
REFERENCES inventory_movements (movement_id)
ON DELETE CASCADE;

ALTER TABLE movement_returns
ADD CONSTRAINT fk_movement_returns_item
FOREIGN KEY (
    return_id,
    line_number
)
REFERENCES return_items (
    return_id,
    line_number
)
ON DELETE CASCADE;

ALTER TABLE movement_sales
ADD CONSTRAINT uq_movement_sales_sale_item
UNIQUE (sale_id, line_number);

ALTER TABLE movement_goods_receipts
ADD CONSTRAINT uq_movement_goods_receipts_item
UNIQUE (goods_receipt_id, line_number);

ALTER TABLE movement_returns
ADD CONSTRAINT uq_movement_returns_return_item
UNIQUE (return_id, line_number);

-- ============================================================
-- STORES
-- ============================================================

ALTER TABLE stores
ADD CONSTRAINT uq_stores_store_name
UNIQUE (store_name);

-- ============================================================
-- Simulation runs
-- ============================================================

ALTER TABLE simulation_runs
ADD CONSTRAINT chk_simulation_runs_status
CHECK (status IN ('running', 'completed', 'failed'));

ALTER TABLE simulation_runs
ADD CONSTRAINT chk_simulation_runs_dates
CHECK (target_end_date >= start_date);

ALTER TABLE simulation_runs
ADD CONSTRAINT chk_simulation_runs_last_completed
CHECK (
    last_completed_date IS NULL
    OR last_completed_date BETWEEN start_date AND target_end_date
);

ALTER TABLE simulation_runs
ADD CONSTRAINT chk_simulation_runs_last_partial
CHECK (
    last_partial_datetime IS NULL
    OR last_partial_datetime::date BETWEEN start_date AND target_end_date
);
