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

-- Employment contracts
ALTER TABLE employment_contracts
ADD CONSTRAINT fk_employment_contracts_employee
FOREIGN KEY (employee_id)
REFERENCES employees (employee_id);

-- Product prices
ALTER TABLE product_prices
ADD CONSTRAINT fk_product_prices_product
FOREIGN KEY (product_id)
REFERENCES products (product_id);


-- Product suppliers
ALTER TABLE product_suppliers
ADD CONSTRAINT fk_product_suppliers_product
FOREIGN KEY (product_id)
REFERENCES products (product_id);

ALTER TABLE product_suppliers
ADD CONSTRAINT fk_product_suppliers_supplier
FOREIGN KEY (supplier_id)
REFERENCES suppliers (supplier_id);


-- Inventory
ALTER TABLE inventory
ADD CONSTRAINT fk_inventory_store
FOREIGN KEY (store_id)
REFERENCES stores (store_id);

ALTER TABLE inventory
ADD CONSTRAINT fk_inventory_product
FOREIGN KEY (product_id)
REFERENCES products (product_id);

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

ALTER TABLE sale_items
ADD CONSTRAINT fk_sale_items_sale
FOREIGN KEY (sale_id)
REFERENCES sales (sale_id)
ON DELETE CASCADE;

ALTER TABLE sale_items
ADD CONSTRAINT fk_sale_items_product
FOREIGN KEY (product_id)
REFERENCES products (product_id);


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

ALTER TABLE purchase_order_items
ADD CONSTRAINT fk_purchase_order_items_order
FOREIGN KEY (purchase_order_id)
REFERENCES purchase_orders (purchase_order_id);

ALTER TABLE purchase_order_items
ADD CONSTRAINT fk_purchase_order_items_product
FOREIGN KEY (product_id)
REFERENCES products (product_id);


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
