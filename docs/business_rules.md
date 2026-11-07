# Business Rules

## Returns
- Only approved returns are recorded.
- Every return must be approved by a supervisor employee.
- Returned quantity cannot exceed the remaining returnable quantity from the original sale line.
- Inventory is increased only when `return_to_stock = true`.


## Goods receipts
- A each purchase order is received in full through a single goods receipt. <FONT COLOR='RED'> **The data model supports multiple and partial receipts for future extensions.** </FONT>
- Total received quantity for a purchase order line cannot exceed the ordered quantity.

---

## Inventory

- Sales generate negative inventory movements.
- Goods receipts generate positive inventory movements.
- Returns generate positive inventory movements only when the returned item goes back to stock.

---

## Database actors and access model

The database uses PostgreSQL roles to separate ownership, administration,
business operations, customer-facing operations, and auditing.

- `synthetic_owner` owns database objects and does not allow login.
- `synthetic_admin` provides permissions for master-data administration.
- `admin01`, `admin02`, and `admin03` are simulated administrators and inherit
  permissions from `synthetic_admin`.
- `synthetic_business` provides permissions required by the central business
  application.
- `business_app` represents the central application and handles operational
  transactions such as sales, returns, purchase orders, and goods receipts.
- `synthetic_web` provides permissions required by the customer-facing
  application.
- `customer_web` represents the customer-facing application used for customer
  registration and loyalty-card operations.
- `synthetic_auditor` provides read-only business access and database auditing
  and observability capabilities.
- The human database user inherits permissions from `synthetic_auditor`.

Cashiers and other operational employees are business identities and are not
PostgreSQL users. Their activity is associated with the corresponding
`employee_id`.

Inventory movements are generated as a consequence of business events.
Applications must not independently generate arbitrary inventory movements.

The current inventory represents the present state, while inventory movements
represent the historical ledger from which that state can be reconciled.

## Supplier Cost and Retail Pricing

### Supplier cost evolution

Supplier costs evolve over time and are stored as historical
versions in `product_suppliers`.

- Supplier costs are reviewed monthly.
- Approximately 5% of active product-supplier relationships are
  selected for review each month.
- Annual inflation is simulated between 2.5% and 3.5%.
- The annual inflation rate is converted to an equivalent monthly
  compounded rate.
- Supplier costs may also experience product-specific positive or
  negative adjustments.
- Small adjustments should be more common than large adjustments.
- A cost change closes the current `product_suppliers` record by
  setting `valid_to` and creates a new active version.
- Existing purchase orders retain their historical unit cost.
- New purchase orders use the supplier cost valid on the order date.

### Retail price evolution

Retail prices are reviewed independently from supplier cost changes.

- Approximately 5% of products are selected for price review each month.
- Retail price decisions consider the current supplier cost, margin,
  and recent product demand.
- Supplier cost increases do not have to be passed immediately or
  completely to the customer.
- Supplier cost decreases do not necessarily result in an equivalent
  retail price decrease.
- Strong demand biases price adjustments upward.
- Weak demand biases price adjustments downward.
- Commercial price adjustments are limited to approximately ±10%.
- Small price adjustments should be more common than large ones.
- Retail prices must preserve a minimum margin over supplier cost.
- Prices are rounded to two decimal places.
- Price changes create historical versions in `product_prices`.
- Historical sale items retain the price actually charged at the
  time of sale.