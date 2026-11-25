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

## Getting Started

QueryCash can run as a self-contained Docker environment. PostgreSQL, database roles, source data, initial business state, and simulated activity are created automatically.

### Requirements

You only need:

- Git
- Docker Desktop (Windows/macOS) or Docker Engine with Docker Compose (Linux)

A local PostgreSQL or Python installation is not required when running QueryCash with Docker.

### 1. Clone the repository

```bash
git clone https://github.com/gbervis/querycash.git
cd synthetic-database
```

### 2. Configure the environment

Create your local `.env` file from the provided example:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Then edit `.env` and choose:

- a PostgreSQL administrator password;
- a username and password for your human database user;
- the host port used to expose PostgreSQL.

Technical database credentials used by QueryCash are generated automatically and persisted by Docker. They do not need to be configured manually.

### 3. Configure the simulation

Simulation settings are defined in:

```text
config/simulation.yaml
```

For example:

```yaml
simulation:
  start_datetime: 2021-01-03T00:00:00
  end_datetime: 2021-01-20T23:59:59
  scale: small
  random_seed: 42
```

Both `start_datetime` and `end_datetime` are inclusive. QueryCash is designed to simulate business activity from January 3, 2021 onward. The simulation may start on any later date, but dates before January 3, 2021 are outside the supported simulation period and correct behavior is not guaranteed. Once a persistent business has been initialized, `start_datetime` should be treated as the beginning of its timeline; to extend an existing simulation, move `end_datetime` forward rather than changing the start date. 

The random seed makes the simulation reproducible.

### 4. Start QueryCash

Build and start the environment:

```bash
docker compose up --build -d
```

On the first run, QueryCash automatically:

1. starts PostgreSQL;
2. generates technical database credentials;
3. creates database roles, permissions, schema, and functions;
4. downloads the required product dataset;
5. generates the initial business state;
6. simulates business activity through the configured end date.

Depending on the configured simulation period and scale, the initial run may take some time.

You can follow the startup process with:

```bash
docker compose logs -f
```

### 5. Persistent state

QueryCash uses Docker volumes to preserve the PostgreSQL database, generated technical credentials, and downloaded source data.

Stopping the environment does not delete the business:

```bash
docker compose down
```

Starting it again preserves the existing database and resumes simulation from the last completed date when additional activity is required:

```bash
docker compose up -d
```

### 6. Run the integration tests

Integration tests run in their own Docker profile and use the same PostgreSQL environment and generated technical credentials:

```bash
docker compose --profile test run --rm test
```

The test environment is opt-in and is not executed during a normal `docker compose up`.

### Resetting QueryCash

To completely recreate the environment from scratch:

```bash
docker compose down -v
docker compose up --build -d
```

> **Warning:** `docker compose down -v` permanently removes the Docker volumes used by QueryCash, including the PostgreSQL database and its simulated business history.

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

**QueryCash currently provides a reproducible PostgreSQL environment, relational database, and persistent business lifecycle simulator.**

The project is under active development and is being expanded progressively as a Data Engineering learning environment.

---

<div align="center">

### 🛒 **QueryCash — Select & Save**

#### *Generate the business. Engineer the data.*

<br>

Designed and developed by  
[**Giusseppe Benito Bervis Quintero**](https://www.linkedin.com/in/giusseppe-bervis/)

</div>
