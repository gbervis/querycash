# Business Rules

## Returns
- Only approved returns are recorded.
- Every return must be approved by a supervisor employee.
- Returned quantity cannot exceed the remaining returnable quantity from the original sale line.
- Inventory is increased only when `return_to_stock = true`.


## Goods receipts
- A each purchase order is received in full through a single goods receipt. <FONT COLOR='RED'> **The data model supports multiple and partial receipts for future extensions.** </FONT>
- Total received quantity for a purchase order line cannot exceed the ordered quantity.

## Inventory

- Sales generate negative inventory movements.
- Goods receipts generate positive inventory movements.
- Returns generate positive inventory movements only when the returned item goes back to stock.

