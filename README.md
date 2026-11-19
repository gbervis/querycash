<div align="center">

<img src="docs/assets/querycash.png" alt="QueryCash" width="400">

### A living retail business, generated one transaction at a time.

A synthetic **relational database and business simulator** built to explore **SQL, Python, PostgreSQL, and Data Engineering** through an evolving retail business.


<br>

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql&logoColor=white)
![Tests](https://img.shields.io/badge/Integration_Tests-Passing-2EA44F?logo=pytest&logoColor=white)
![Status](https://img.shields.io/badge/Status-Active_Development-orange)

</div>

---

## Overview

Unlike a static synthetic dataset, this project simulates a business that changes over time.

**QueryCash gives you a business.**

Stores open. Customers arrive and leave. Employees are hired, promoted and terminated. Supplier costs change. Retail prices react. Products are sold, returned and replenished.

All of it happens **chronologically**, allowing the database to preserve the history and state of the business as it evolves.

> ### **Python decides what happens; PostgreSQL guarantees how it happens.**

Python drives the simulation. PostgreSQL acts as the operational system of record, enforcing transactional integrity, permissions, business rules and historical consistency.

The result is a reusable environment for progressively exploring real Data Engineering concepts such as **SQL analytics, ETL, data warehousing, CDC, data quality, observability and distributed data processing**.

---

## What happens inside QueryCash?

The current simulation includes:

| Area | Simulated behavior |
|---|---|
| 🛒 **Sales** | Transactions, sale items and inventory consumption |
| ↩️ **Returns** | Approved returns and optional stock recovery |
| 📦 **Procurement** | Purchase orders and goods receipts |
| 🏷️ **Pricing** | Historical retail price evolution |
| 🚚 **Suppliers** | Historical supplier cost evolution |
| 👥 **Customers** | Customer growth and inactivity |
| ⭐ **Loyalty** | Bronze, Silver and Gold tier evolution |
| 👔 **Employees** | Hiring, turnover and internal promotions |
| 📈 **Workforce** | Store-level workforce growth |
| 🏪 **Stores** | Scheduled openings with workforce and inventory |
| 📊 **Inventory** | Current stock plus historical movement ledger |

Business events are processed chronologically so that later events depend on the state created by earlier ones.

---

## Operational Database

QueryCash uses **PostgreSQL** as its operational database.

The relational model represents stores, products, suppliers, customers, employees and the transactions connecting them.

Historical structures preserve how the business changes over time rather than storing only its latest state.

Examples include:

- product price history;
- supplier cost history;
- employee contracts;
- inventory movements;
- sales and returns.

This makes the database useful not only for querying the present, but also for reconstructing the past.

---

## Relational Model

The database is designed as a normalized relational model representing the operational activity and lifecycle of QueryCash.

<div align="center">

<!-- Relational model diagram -->
<img src="docs/assets/relational-model.png" alt="QueryCash relational model" width="800">

</div>

<br>

The model is also available in DBML format at
[`docs/schema.dbml`](docs/schema.dbml).

---

## Access Model

QueryCash does not run everything through a single database superuser.

PostgreSQL roles separate database ownership, administration, business operations, customer-facing operations, testing, and auditing.

Operational employees such as cashiers and supervisors are represented as business entities rather than PostgreSQL users.

Business operations are executed through controlled database functions, while PostgreSQL provides the final enforcement layer for permissions and transactional rules.

---

## A Business That Evolves Over Time

The simulator supports configurable periods and activity scales.

```yaml
simulation:
  start_datetime: 2021-01-04
  end_datetime: 2021-03-01
  scale: medium
```

A deterministic random seed makes simulations reproducible.

The engine processes events chronologically, allowing the database state produced today to influence what can happen tomorrow.

```text
Initialize business
        │
        ▼
   Day 1 ──────► Day 2 ──────► Day 3 ──────► ...
     │             │             │
   Sales         Sales         Sales
   Orders        Returns       Receipts
     │             │             │
     └─────────────┴─────────────┘
                   │
                   ▼
          Business state evolves
```

Monthly and quarterly lifecycle events add longer-term changes such as pricing reviews, customer growth, employee turnover and loyalty evolution.

---

## Project Architecture

```text
synthetic-database/
│
├── config/                 # Simulation configuration
├── data/                   # Raw source data
├── docs/                   # Schema and business documentation
├── scripts/                # Setup and execution scripts
│
├── sql/
│   ├── setup/              # PostgreSQL roles and permissions
│   ├── schema/             # Tables, constraints and indexes
│   └── functions/          # Controlled business operations
│
├── src/
│   └── synthetic_database/
│       ├── generators/     # Initial synthetic business state
│       ├── ingestion/      # External dataset ingestion
│       └── simulation/     # Business simulation engine
│
└── tests/
    └── integration/        # PostgreSQL integration tests
```

---

## Designed as a Data Engineering Playground

QueryCash is intentionally built incrementally.

The operational database and simulator form the **source system**. Future phases can build additional Data Engineering layers around the same evolving business.

Potential future areas include:

- ETL and analytical pipelines
- Data warehousing
- Change Data Capture (CDC)
- Data quality and observability
- Performance and scalability
- Distributed data processing

The objective is to reuse the **same source business** as the engineering architecture becomes progressively more sophisticated.

---

## Data Sources

Product data is based on the **BigBasket Products dataset**.

The remaining business entities and activity are generated synthetically, using deterministic random generation where appropriate.

More information is available in [`docs/data_sources.md`](docs/data_sources.md).

---

## Business Rules

The simulator follows explicit business and temporal rules rather than generating unrelated random records.

They are documented in:

### ➜ [`docs/business_rules.md`](docs/business_rules.md)

---

## 🚧 Project Status

**QueryCash currently provides a functional relational database and business lifecycle simulator.**

The project is under active development and is being expanded progressively as a Data Engineering learning environment.

Installation and deployment instructions will be added once the environment is packaged for reproducible deployment.

---

<div align="center">

### 🛒 **QueryCash — Select & Save**

#### *Generate the business. Engineer the data.*

<br>

Designed and developed by  
[**Giusseppe Benito Bervis Quintero**](https://www.linkedin.com/in/giusseppe-bervis/)

</div>
