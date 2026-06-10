# Expense Sharing Service

Ever been on a trip where someone pays for dinner, someone else books the hotel, and by the end nobody knows who owes what? This project solves that.

It's a backend API service where a group of friends can log expenses, split them fairly, and track exactly who owes whom — and by how much. Built as part of the Decentro SDE Intern Assignment.

The focus of this project was **database design first**. Before writing a single route, the schema was designed to handle real-world complexity — equal and custom splits, debt netting across multiple expenses, settlement tracking, and concurrency safety. Everything else flows naturally from a well-designed schema.


## What It Does

- Create users and expense groups
- Add members to groups
- Record expenses — splits automatically among all members
- Supports custom unequal splits too
- Calculate net balances — who owes whom after everything
- Settle debts and watch balances update
- Smart settlement suggestions — minimum transactions to clear all debts
- Handles concurrency — no double submissions, no over-payments, no race conditions on splits


## Tech Stack

Layer      | Technology            
-----------|--------------
Language   | Python 3.10+         
Framework  | FastAPI              
Database   | MySQL               
ORM        | SQLAlchemy 
Validation | Pydantic            
Testing    | Pytest + SQLite 


## Setting Up the Project

Follow these steps exactly — the order matters.

### Step 1 — Create a dedicated parent folder and clone the project into it

Pick a folder where you want to work. Inside that folder, clone this repo:

```bash
git clone https://github.com/yourusername/expense-sharing.git
```

You should now have a structure like:

```
your-folder/
└── expense-sharing/   ← the cloned project
```

### Step 2 — Create the virtual environment in the parent folder

Go up one level (into `your-folder`, not inside the project) and create the virtual environment there:

bash: 
cd your-folder
python -m venv .venv

Why here? So the `.venv` folder stays outside the project and doesn't get committed to Git.

### Step 3 — Install FastAPI first

Before activating, install FastAPI with the standard extras:

bash: 
.venv\Scripts\pip install "fastapi[standard]"


**On Mac/Linux:**
bash: 
.venv/bin/pip install "fastapi[standard]"


### Step 4 — Activate the virtual environment

**Windows:**
```bash
.venv\Scripts\activate
```

**Mac/Linux:**
```bash
source .venv/bin/activate
```

You'll see `(.venv)` appear at the start of your terminal line. That means it's active.

### Step 5 — Go into the project folder

```bash
cd expense-sharing
```

### Step 6 — Create the .env file

Create a file named `.env` in the project root (same level as `main.py`) with this content:

```
DATABASE_URL=mysql+pymysql://root:your_password@localhost:3306/expense_sharing
DEBUG=True
```

Replace `your_password` with your actual MySQL root password.

> If your password contains special characters like `@`, URL-encode them.
> For example: `Khushi@26` becomes `Khushi%4026`

### Step 7 — Create the database in MySQL Workbench

Open MySQL Workbench, connect to your local server, and run:

```sql
CREATE DATABASE expense_sharing;
```

### Step 8 — Install all dependencies

```bash
pip install -r requirements.txt
```

Wait for everything to install successfully.

### Step 9 — Start the server

```bash
fastapi dev main.py
```

You should see:

```
FastAPI   Starting development server 🚀
Uvicorn running on http://127.0.0.1:8000
```

All database tables are created automatically on first startup — no migrations needed.

### Step 10 — Test the API

Open Postman and start hitting the endpoints listed below.

Or visit `http://localhost:8000/docs` in your browser for the interactive Swagger UI — every endpoint is documented and testable directly from the browser.



## Database Design

This was the most thought-through part of the project. The schema was designed before any application code was written.

### The Core Insight — expense_splits Table

The key decision was creating a separate `expense_splits` table instead of just storing the total amount in `expenses`. Every person's individual share gets its own row.

This means:
- Balance calculation is just a query — sum up what each person owes across all splits
- Custom unequal splits work naturally — each row just has a different `amount_owed`
- The payer is never inserted into `expense_splits` — they don't owe themselves
- Full audit trail — you can always see exactly how every rupee was divided

### Why DECIMAL and Not FLOAT for Money

All monetary columns use `DECIMAL(10, 2)`, not `FLOAT`. Float uses binary representation which causes rounding errors — `0.1 + 0.2` gives `0.30000000000000004` in floating point. DECIMAL stores exact values. Python's `Decimal` type is used in the service layer for the same reason.

### Tables

**users**
| Column     | Type         | Notes                    |
|------------|--------------|--------------------------|
| id         | INT (PK)     | Auto-increment           |
| name       | VARCHAR(100) | Required                 |
| created_at | DATETIME     | Auto-set on insert       |

**groups**
| Column     | Type         | Notes                    |
|------------|--------------|--------------------------|
| id         | INT (PK)     | Auto-increment           |
| name       | VARCHAR(100) | Required                 |
| created_at | DATETIME     | Auto-set on insert       |

**group_members**
| Column    | Type     | Notes                                      |
|-----------|----------|--------------------------------------------|
| id        | INT (PK) |                                            |
| group_id  | INT (FK) | → groups.id                                |
| user_id   | INT (FK) | → users.id                                 |
| joined_at | DATETIME |                                            |
| UNIQUE    |          | (group_id, user_id) — no duplicate members |

**expenses**
| Column          | Type          | Notes                                   |
|-----------------|---------------|-----------------------------------------|
| id              | INT (PK)      |                                         |
| group_id        | INT (FK)      | → groups.id                             |
| paid_by         | INT (FK)      | → users.id                              |
| amount          | DECIMAL(10,2) | Must be > 0                             |
| description     | VARCHAR(255)  | Required                                |
| category        | VARCHAR(50)   | Default: "General"                      |
| idempotency_key | VARCHAR(64)   | UNIQUE — blocks duplicate submissions   |
| created_at      | DATETIME      |                                         |

**expense_splits** ← the most important table
| Column      | Type          | Notes                   |
|-------------|---------------|-------------------------|
| id          | INT (PK)      |                         |
| expense_id  | INT (FK)      | → expenses.id           |
| user_id     | INT (FK)      | → users.id (the debtor) |
| amount_owed | DECIMAL(10,2) | Their exact share       |

**settlements**
| Column          | Type          | Notes                        |
|-----------------|---------------|------------------------------|
| id              | INT (PK)      |                              |
| group_id        | INT (FK)      | → groups.id                  |
| payer_id        | INT (FK)      | → users.id                   |
| payee_id        | INT (FK)      | → users.id                   |
| amount          | DECIMAL(10,2) |                              |
| note            | VARCHAR(255)  | Optional                     |
| idempotency_key | VARCHAR(64)   | UNIQUE — blocks double-pay   |
| settled_at      | DATETIME      |                              |



## API Endpoints

### Users

| Method | Endpoint      | Description    |
|--------|---------------|----------------|
| POST   | `/users`      | Create a user  |
| GET    | `/users`      | List all users |
| GET    | `/users/{id}` | Get user by ID |

```json
POST /users
{ "name": "Mohit" }
```


### Groups

| Method | Endpoint                     | Description        |
|--------|------------------------------|--------------------|
| POST   | `/groups`                    | Create a group     |
| POST   | `/groups/members`            | Add user to group  |
| GET    | `/groups/{group_id}/members` | List group members |

```json
POST /groups
{ "name": "Goa Trip" }

POST /groups/members
{ "group_id": 1, "user_id": 2 }
```


### Expenses

| Method | Endpoint                      | Description               |
|--------|-------------------------------|---------------------------|
| POST   | `/expenses`                   | Add an expense            |
| GET    | `/expenses/groups/{group_id}` | List expenses in a group  |

Equal split — just send the total, it divides automatically:
```json
{
  "group_id": 1,
  "paid_by": 1,
  "amount": 1200,
  "description": "Dinner",
  "category": "Food"
}
```

Custom split — specify each person's share:
```json
{
  "group_id": 1,
  "paid_by": 1,
  "amount": 1000,
  "description": "Hotel",
  "splits": [
    { "user_id": 1, "amount": 500 },
    { "user_id": 2, "amount": 300 },
    { "user_id": 3, "amount": 200 }
  ]
}
```

With idempotency key — safe to retry:
```json
{
  "group_id": 1,
  "paid_by": 1,
  "amount": 600,
  "description": "Lunch",
  "idempotency_key": "any-unique-string-here"
}
```


### Balances

| Method | Endpoint                            | Description                   |
|--------|-------------------------------------|-------------------------------|
| GET    | `/balances?group_id=1`              | Balances for a group          |
| GET    | `/balances/suggestions?group_id=1`  | Optimal settlement suggestions|

```json
GET /balances?group_id=1

{
  "Rahul": { "owes": { "Mohit": 400.0 } },
  "Ankit": { "owes": { "Mohit": 400.0 } }
}
```


### Settlements

| Method | Endpoint       | Description      |
|--------|----------------|------------------|
| POST   | `/settlements` | Record a payment |

```json
{
  "group_id": 1,
  "payer_id": 2,
  "payee_id": 1,
  "amount": 400,
  "note": "Paid via UPI"
}
```


## Testing with Postman

Import the `postman_collection.json` file (in the repo root) into Postman — it has all 15 requests pre-configured and ready to run in order.

Or manually follow this sequence:

```
1.  POST /users                           → Create Mohit
2.  POST /users                           → Create Rahul
3.  POST /users                           → Create Ankit
4.  POST /groups                          → Create "Goa Trip"
5.  POST /groups/members                  → Add Mohit (user_id: 1)
6.  POST /groups/members                  → Add Rahul (user_id: 2)
7.  POST /groups/members                  → Add Ankit (user_id: 3)
8.  POST /expenses                        → Dinner ₹1200, paid by Mohit
9.  GET  /balances?group_id=1             → Rahul owes 400, Ankit owes 400
10. GET  /balances/suggestions?group_id=1 → Optimal payment plan
11. POST /settlements                     → Rahul pays Mohit 400
12. GET  /balances?group_id=1             → Only Ankit owes now
13. POST /expenses (same idempotency_key) → Send twice, no duplicate created
14. POST /expenses (same idempotency_key) → Returns same response as #13
15. POST /settlements (amount: 9999)      → Rejected — cannot over-settle
```


## Product Enhancement — Smart Settlement Suggestions

In a group with many expenses, people end up with cross-debts — A owes B, B owes C, C owes A. Paying each one individually means unnecessary transactions.

`GET /balances/suggestions?group_id=1` uses a greedy algorithm that:
1. Calculates each person's net balance across the whole group
2. Sorts creditors (people owed money) and debtors (people who owe) by amount
3. Matches the largest debtor with the largest creditor repeatedly
4. Returns the minimum number of payments needed to clear everything

```json
{
  "suggestions": [
    { "from": "Rahul", "to": "Mohit", "amount": 400.0 },
    { "from": "Ankit", "to": "Mohit", "amount": 200.0 }
  ],
  "total_transactions": 2
}
```

Time complexity: O(n log n). Tradeoff: suggested payments may be between people who have no direct expense together — mathematically correct, but presented as a suggestion rather than enforced.


## Concurrency Handling

Three real race conditions were identified and fixed:

**1. Double expense submission**
User clicks submit twice or the app retries after a timeout. Without a fix, the same expense gets inserted twice.

Fix: optional `idempotency_key` in the request. Send any unique string per submission attempt. The server returns the original response on retry without re-inserting. A `UNIQUE` DB constraint is the final safety net if two identical keys race through simultaneously.

**2. Member list changes during a split**
A new member joins the group at the exact moment an expense is being split. The split calculation runs against a stale member count.

Fix: `SELECT FOR UPDATE` on the `group_members` rows before reading them. Any concurrent "add member" request waits until the split transaction commits.

**3. Double settlement / over-payment**
Two simultaneous settlement requests for the same debt both read the same outstanding balance, both pass validation, both commit — the debtor pays twice.

Fix: `SELECT FOR UPDATE` on `expense_splits` and existing settlements, then a net balance guard before inserting. The second request waits, recalculates, and gets rejected with HTTP 400 if the debt is already cleared.


## How Balance Calculation Works

1. For every row in `expense_splits` — that user owes `amount_owed` to the expense payer
2. For every row in `settlements` — subtract that amount from the debt
3. Net A↔B pairs — if A owes B ₹400 and B owes A ₹100, result is A owes B ₹300
4. Only non-zero balances are returned

## Architecture Overview

The project uses a clean layered architecture:

```
Request → Router → Service → Model → Database
                ↑
          Schema validates
          the request here
```

- **Routers** are thin — they receive the request and call a service
- **Services** contain all business logic — split calculation, balance netting, concurrency handling
- **Models** define the database tables
- **Schemas** validate incoming data and shape outgoing responses

This separation means each layer can be tested independently. The 13 unit tests in `tests/` run against an in-memory SQLite database — no MySQL required.


## Assumptions

- Expenses split among all members present in the group at the time of recording
- The payer must be a group member
- Custom splits must sum exactly to the total expense amount
- Settlements reduce balance but never delete expense history
- `category` defaults to `"General"` if not provided
- Idempotency keys are optional — the API works without them


## What I'd Improve With More Time

- JWT authentication — users have real accounts, can only access their own groups
- Database migrations with Alembic instead of `create_all` for safer production deploys
- Pagination on expense and balance list endpoints
- Percentage-based splits (50%/30%/20%)
- Monthly spending summaries per user
- Push notifications when a new expense is added to your group
- Soft deletes on expenses — financial records should never be hard deleted
- Distributed locking with Redis for multi-server deployments
