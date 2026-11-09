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
