# Historical Simulation Performance Baselines

## Baseline 001 — Before historical engine optimization

- Date: 2026-11-27
- Scale: small
- Random seed: 42
- Period: 30 days
- Environment: Docker

| Metric | Result |
|---|---:|
| Elapsed time | 80.80 s |
| Throughput | 0.37 days/s |
| Average | 2.69 s/day |
| Sales | 3,526 |
| Purchase orders | 1,194 |
| Goods receipts | 1,111 |
| Returns | 72 |

This baseline represents the historical simulation engine before
performance optimization.

## Initial profiling

A separate profiling run was executed to identify the main performance
bottlenecks before optimization.

| Component | Time | Share |
|---|---:|---:|
| Sales | 66.14 s | 85.9% |
| Goods receipts | 4.86 s | 6.3% |
| Purchase orders | 2.20 s | 2.9% |
| Store openings | 2.00 s | 2.6% |
| Product price changes | 0.73 s | 1.0% |

Total elapsed: 77.01 s.

The sales simulation was identified as the primary optimization target.

## Optimization 001 — Preloaded sales context

- Date: 2026-11-28

Sales-related database state was preloaded once per simulation day instead
of being queried repeatedly for every generated sale.

| Metric | Baseline | Optimization 001 | Change |
|---|---:|---:|---:|
| Elapsed time | 80.80 s | 37.35 s | -53.8% |
| Throughput | 0.37 days/s | 0.80 days/s | +116.2% |
| Average | 2.69 s/day | 1.24 s/day | -53.9% |
| Sales | 3,526 | 3,526 | n/a |
| Purchase orders | 1,194 | 1,198 | n/a |
| Goods receipts | 1,111 | 1,126 | n/a |
| Returns | 72 | 72 | n/a |

### Performance profile

| Component | Time | Share |
|---|---:|---:|
| Sales | 26.04 s | 69.7% |
| Goods receipts | 5.01 s | 13.4% |
| Purchase orders | 2.23 s | 6.0% |
| Store openings | 2.17 s | 5.8% |
| Product price changes | 0.77 s | 2.1% |

The optimization reduced total historical simulation time by more than
half while preserving the generated sales volume.

Sales remain the primary bottleneck and are the next optimization target.

## Optimization 002 — Product price lookup index

- Date: 2026-11-28

A composite index was added to support historical product price lookups
by product and validity start date.

| Metric | Optimization 001 | Optimization 002 | Change |
|---|---:|---:|---:|
| Elapsed time | 37.35 s | 20.13 s | -46.1% |
| Throughput | 0.80 days/s | 1.49 days/s | +86.3% |
| Average | 1.24 s/day | 0.67 s/day | -46.0% |
| Sales | 3,526 | 3,526 | n/a |
| Purchase orders | 1,198 | 1,198 | n/a |
| Goods receipts | 1,126 | 1,126 | n/a |
| Returns | 72 | 72 | n/a |

### Sales SQL profile

| Metric | Optimization 001 | Optimization 002 | Change |
|---|---:|---:|---:|
| Sales simulation | 26.04 s | 9.20 s | -64.7% |
| `record_sale()` total | 22.44 s | 6.98 s | -68.9% |
| `record_sale()` average | 6.37 ms | 1.98 ms | -68.9% |

The index reduced the cost of temporal product price lookups without
changing the sale transaction logic.

Compared with the original 80.80 s baseline, total historical simulation
time was reduced by approximately 75%.


## Optimization 003 — Goods receipt item lookup index

- Date: 2026-11-28

A composite index was added to support received quantity lookups by
purchase order and purchase order line.

The optimization targets the access pattern used by `receive_goods()`
when validating previously received quantities and determining whether
a purchase order has been fully received.

| Metric | Optimization 002 | Optimization 003 | Change |
|---|---:|---:|---:|
| Elapsed time | 20.13 s | 16.40 s | -18.5% |
| Throughput | 1.49 days/s | 1.83 days/s | +22.8% |
| Average | 0.67 s/day | 0.55 s/day | -17.9% |
| Sales | 3,526 | 3,526 | n/a |
| Purchase orders | 1,198 | 1,198 | n/a |
| Goods receipts | 1,126 | 1,126 | n/a |
| Returns | 72 | 72 | n/a |

### Goods receipt SQL profile

| Metric | Before index | After index | Change |
|---|---:|---:|---:|
| Goods receipt simulation | 8.15 s | 2.23 s | -72.6% |
| `receive_goods()` total | 7.87 s | 2.05 s | -73.9% |
| `receive_goods()` calls | 1,126 | 1,126 | 0.0% |
| `receive_goods()` average | 6.99 ms | 1.82 ms | -74.0% |

The index substantially reduced the cost of repeated goods receipt
quantity lookups without changing the transactional logic of
`receive_goods()`.

At this point, goods receipts were no longer a dominant bottleneck in
the historical simulation engine.

Compared with the original 80.80 s baseline, the measured historical
simulation time had been reduced by approximately 80%.

## Final clean benchmark

- Date: 2026-11-28

After removing all temporary profiling instrumentation, the optimized
historical simulation engine was benchmarked again from a clean database.

| Metric | Original baseline | Final | Change |
|---|---:|---:|---:|
| Elapsed time | 80.80 s | 17.39 s | -78.5% |
| Throughput | 0.37 days/s | 1.72 days/s | +364.9% |
| Average | 2.69 s/day | 0.58 s/day | -78.4% |
| Sales | 3,526 | 3,526 | unchanged |
| Purchase orders | 1,194 | 1,198 | n/a |
| Goods receipts | 1,111 | 1,126 | n/a |
| Returns | 72 | 72 | unchanged |

The optimized historical simulation engine is approximately 4.65 times
faster than the original baseline.

The final benchmark contains no temporary profiling instrumentation and
measures the historical simulation end-to-end.
