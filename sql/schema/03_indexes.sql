-- ============================================================
-- LOYALTY CARDS
-- ============================================================

-- A customer may have multiple loyalty cards over time,
-- but only one card can be active at any given moment.
--
-- This partial unique index preserves historical cards while
-- preventing duplicate active memberships for the same customer.
CREATE UNIQUE INDEX uq_loyalty_cards_active_customer
ON loyalty_cards (customer_id)
WHERE is_active = true;

-- ============================================================
-- PRODUCT PRICES
-- ============================================================

-- Supports historical price lookups for a product at a given
-- point in time, prioritizing the most recent valid price.
CREATE INDEX idx_product_prices_product_valid_from
ON product_prices (product_id, valid_from DESC);

-- ============================================================
-- GOODS RECEIPT ITEMS
-- ============================================================

-- Supports received quantity lookups for individual
-- purchase order lines.
CREATE INDEX idx_goods_receipt_items_purchase_order_line
ON goods_receipt_items (
    purchase_order_id,
    purchase_order_line_number
);