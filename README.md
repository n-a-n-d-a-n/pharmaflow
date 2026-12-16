# PharmaFlow

**Pharmacy inventory and order management · DBMS course project**

PharmaFlow tracks how sales and supplier deliveries change the stock of each medicine. A sale produces a PDF invoice. A purchase order changes inventory only when its status moves into or out of **Received**.

[Run locally](#run-locally) · [Try a transaction](#try-a-transaction) · [ER diagram](#database-design) · [Access by role](#access-by-role) · [Tests](#verification)

| Application | Database | Interface | Reports |
| --- | --- | --- | --- |
| Python 3.12, Flask, Werkzeug | SQLite, Flask-SQLAlchemy | Jinja, Tailwind CSS, JavaScript | Chart.js, xhtml2pdf |

## Run locally

Use Python 3.12 and Git. Start from a fresh clone with no external `DATABASE_URL` set.

```sh
git clone https://github.com/n-a-n-d-a-n/pharmaflow.git
cd pharmaflow
# To try the maintenance version before it is merged
git switch maintenance/pharmaflow-polish
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

**macOS or Linux**

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Open [PharmaFlow](http://127.0.0.1:5000/login) and sign in for the local demo with `admin@pharma.com` and `admin123`. Stop the server with Ctrl+C. Styles, icons and charts load from public CDNs.

The first launch creates `instance/pharma.db`. An empty database gets 80 medicines, 50 customers, 10 suppliers, 100 sales, 50 purchase orders and 12 user accounts. Restarting preserves existing records. Names and stock levels vary between installations.

<details>
<summary>Flask CLI, configuration and troubleshooting</summary>

With the virtual environment active, you can also run these commands from the repository root.

```sh
python -m flask --app app init-demo
python -m flask --app app run
```

- **Missing tables** — Run `init-demo` before starting the Flask CLI. The command skips seeding if any application table has records.
- **Database location** — Flask resolves the default `sqlite:///pharma.db` relative to its instance directory. Use a separate empty SQLite file for experiments. Back up existing databases before changing their schema. Table creation does not migrate old columns.
- **Sessions** — Set `SECRET_KEY` in the environment to keep sessions valid across restarts. Otherwise each process generates a new key.
- **SQL lab** — [database.sql](database.sql) drops and recreates tables and contains placeholder password hashes. Run it only in a disposable database. The Flask demo initializes its own data.

</details>

## Try a transaction

Sign in as the demo administrator. In **Medicines**, pick an in-date item with at least three units and note its stock. The example below starts at 10.

| Action | Stock | What to observe |
| --- | ---: | --- |
| Place a customer order for 3 units | 7 | The invoice opens as a PDF. Reopen it from Orders. |
| Create a supplier purchase order for 5 units | 7 | The order starts as Pending. |
| Mark that purchase as Received | 12 | The delivery adds five units. |
| Submit Received again | 12 | A repeat submission adds nothing. |
| Change the same purchase to Cancelled | 7 | The receipt is reversed if all five units remain available. |

**Try a rollback.** Submit a sale with two different medicines. Give the first a valid quantity and request more of the second than is available. Check both stock counts. Neither changes and no sale is saved. Repeated rows for one medicine are combined before the stock check.

## Database design

The [SQLAlchemy models](app.py) define nine tables. Seven participate in inventory transactions. The two line-item tables resolve the many-to-many relationships between orders and medicines.

```mermaid
erDiagram
    customers ||--o{ orders : places
    orders ||--o{ order_items : contains
    medicines ||--o{ order_items : sold
    suppliers ||--o{ purchase_orders : supplies
    purchase_orders ||--o{ purchase_order_items : contains
    medicines ||--o{ purchase_order_items : restocked
    customers {
        int customer_id PK
        string name
    }
    orders {
        int order_id PK
        int customer_id FK
        string doctor_name
        date date
    }
    order_items {
        int order_item_id PK
        int order_id FK
        int medicine_id FK
        int quantity
    }
    medicines {
        int medicine_id PK
        string name
        string category
        float price
        date expiry_date
        int stock
    }
    suppliers {
        int supplier_id PK
        string name
    }
    purchase_orders {
        int po_id PK
        int supplier_id FK
        string status
        date date
    }
    purchase_order_items {
        int poi_id PK
        int po_id FK
        int medicine_id FK
        int quantity
    }
```

The diagram shows selected columns. Two independent tables complete the schema. `users` stores unique email addresses, password hashes and roles. `messages` records contact submissions, including the subject. Doctor names are text fields on sales orders.

### Where to see DBMS concepts

| Concept | Implementation |
| --- | --- |
| Atomicity | A single commit saves the order, its items and stock changes. A failed line rolls back the transaction. |
| Integrity | SQLite checks foreign keys. The application validates item references and positive quantities. |
| Concurrent writes | A conditional stock update checks availability at write time. A receipt update checks the previous status before applying stock changes. |
| Aggregation | The dashboard groups order counts by month, ranks medicines by units sold, lists low balances and groups expiry dates by month. |
| Search | Medicine, customer and supplier directories support browsing and search. Medicine filters include category, price, stock and expiry sorting. |

## Access by role

All seven named demo accounts use the email domain `@pharma.com`. Append it to the login name below. These credentials are for a local classroom demonstration only.

| Role | Login name | Demo password | Dashboard | Sales and invoices | Purchases |
| --- | --- | --- | --- | --- | --- |
| Administrator | admin | admin123 | Yes | Create and view | Create and update |
| Pharmacist | pharma | pharma123 | Yes | Create and view | Create and update |
| Doctor | doctor | doctor123 | Yes | Create and view | — |
| Inventory manager | inventory | inventory123 | Yes | — | Create and update |
| Supplier | supplier | supplier123 | — | — | View sample supplier |
| Receptionist | reception | reception123 | — | Create and view | — |
| Auditor | auditor | auditor123 | Yes | View | View |

## Verification

Run the checks from the repository root with the virtual environment active. On Windows, replace `python` with `.\.venv\Scripts\python.exe` if the environment is inactive.

```sh
python -m pip check
python -m unittest discover -s tests -v
```

The [test suite](tests/test_pharmaflow.py) uses an in-memory SQLite database. It covers the demo login, page rendering, role permissions, PDF output, transaction rollback, duplicate receipts, invalid orders and agreement between the SQL example and model columns and foreign keys. [GitHub Actions](.github/workflows/checks.yml) also checks the shared JavaScript syntax on pushes and pull requests.

## Scope and limitations

- Use synthetic records only. The demo has public credentials and no per-supplier account mapping. The supplier view shows the first sample supplier.
- Invoices calculate totals from current medicine prices. Historical price snapshots, taxes and batch-level inventory are outside this version.
- The catalogue marks stock below 10 as low and flags upcoming expiry within 30 days. Expiry badges are informational. This application is a teaching exercise and does not perform clinical or dispensing checks.
