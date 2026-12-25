# SmartRetailAI – Intelligent Food Waste Reduction System

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1.1-000000?style=flat-square&logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?style=flat-square&logo=sqlite&logoColor=white)
![HTML5](https://img.shields.io/badge/HTML5-E34F26?style=flat-square&logo=html5&logoColor=white)
![CSS3](https://img.shields.io/badge/CSS3-1572B6?style=flat-square&logo=css3&logoColor=white)
![Jinja2](https://img.shields.io/badge/Jinja2-Templates-B41717?style=flat-square)

## Project Overview

SmartRetailAI is a lightweight retail inventory tracking web application built with **Python, Flask, and SQLite**. It helps store operators monitor product stock, prices, and expiry dates in one place, automatically sorting inventory so expired and soon-to-expire items surface at the top of the dashboard for timely action.

> **Note:** The current version is a rule-based inventory and expiry-monitoring web application. It does **not** yet include machine learning models, AI integrations, user authentication, or product editing. See [Future Enhancements](#future-enhancements) for the planned roadmap.

## Problem Statement

Retailers and small grocery stores lose revenue and generate avoidable food waste when perishable items sit on shelves past their expiry dates without clear visibility. Manual spreadsheets and paper logs make it difficult to quickly identify which products are already expired or approaching expiry, delaying markdowns, promotions, or stock rotation.

## Objectives

- Provide a simple, browser-based dashboard for tracking retail inventory and expiry dates.
- Automatically calculate days remaining and classify products into actionable expiry risk levels.
- Clearly distinguish already-expired products from items expiring soon.
- Ensure reliable, validated, and secure product creation and deletion backed by SQLite.
- Keep setup lightweight with zero external APIs or paid dependencies.

## Implemented Features

- **Inventory Dashboard (`GET /`)**
  - Responsive navigation bar and summary KPI cards showing **Total Products**, **Total Stock**, **Expired Items**, and **High Risk Items**.
  - Segmented **Shelf-Life Distribution** bar showing the proportion of `Expired`, `High`, `Medium`, and `Low` risk items.
  - Client-side instant **search by product name** and **risk filter chips** (`All`, `Expired`, `High`, `Medium`, `Low`) with a live result counter.
  - Tabular product listing sorted with expired and soonest-expiring items first, including out-of-stock indicators (`0 · Out`) and tabular numeral alignment.
  - Clear expiry countdown labels (`N days ago`, `Today`, `1 day`, `N days`).
  - Color-coded expiry risk pill badges (`Expired`, `High`, `Medium`, `Low`, and `Unknown` for malformed dates).
  - Dismissible flash notifications for successful additions, deletions, and error feedback.
  - Empty-state prompts when no products exist or when filters return no matches.
- **Add Product (`GET / POST /add`)**
  - Client-side and server-side validation for product name, stock (non-negative integer), price (positive finite number up to 2 decimal places), and strict `YYYY-MM-DD` expiry date.
  - Live client-side **Expiry Risk Preview** badge as you select an expiry date.
  - Preserves entered form values when validation fails and reports clear error messages.
  - Parameterized SQLite insert queries.
- **Secure Delete Product (`POST /delete/<id>`)**
  - Uses HTTP `POST` (rejecting unsafe `GET` deletion requests with `405 Method Not Allowed`).
  - Session-backed CSRF token verification on both `/add` and `/delete/<id>`.
  - Accessible in-page **Delete Confirmation Modal** (supports Cancel, backdrop click, and `Escape` key) before removing a product.
  - Graceful handling for invalid or nonexistent product IDs.
- **Error Handling & Database Resilience**
  - Automatic SQLite schema initialization on application startup (`init_db()`).
  - Custom `404`, `405`, and `500` error pages matching the application theme.
  - Security response headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`).
- **Optional Sample Data Seeder (`insert_data.py`)**
  - Inserts four sample products with dates relative to today covering every risk category (`Expired`, `High`, `Medium`, `Low`).
  - Skips seeding if the database already contains records (pass `--force` to append).

## Technology Stack

| Layer | Technology |
| --- | --- |
| Backend Framework | Python 3.11+, Flask 3.1.1 |
| Database | SQLite 3 (Python standard library `sqlite3`) |
| Templating | Jinja2 |
| Frontend | HTML5, CSS3, minimal vanilla JavaScript (delete confirmation) |
| Security (built-in) | `secrets`, `hmac`, parameterized SQL, session CSRF tokens |

## System Architecture

```mermaid
flowchart LR
    Browser["Web Browser"] -->|"GET /, GET/POST /add, POST /delete/:id"| Flask["Flask App (app.py)"]
    Flask -->|"Validation, CSRF & Expiry Logic"| Helpers["classify_expiry / validate_product_form"]
    Flask -->|"Parameterized SQL"| DBModule["Database Helper (database.py)"]
    DBModule --> SQLite[("SQLite (store.db)")]
    Flask -->|"Jinja2 Render"| Templates["HTML Templates + style.css"]
    Templates --> Browser
```

## Project Folder Structure

```text
SmartRetailAI/
├── app.py                  # Flask routes, CSRF checks, validation, expiry logic
├── database.py             # SQLite connection helper and schema initializer
├── insert_data.py          # Optional sample data seeder (dynamic expiry dates)
├── requirements.txt        # Python dependencies (Flask)
├── .gitignore              # Excludes venv, cache, secrets, and local store.db
├── README.md               # Project documentation
├── static/
│   └── style.css           # Application styling
└── templates/
    ├── index.html          # Inventory dashboard and delete confirmation UI
    ├── add_product.html    # Add product form with validation feedback
    └── error.html          # Friendly 400 / 404 / 405 / 500 error page
```

> `store.db` is intentionally excluded from Git via `.gitignore` and is created automatically when the app starts (or when running `python database.py`).

## Database Schema

Table: `products`

| Column | Type | Constraints (fresh DB) | Description |
| --- | --- | --- | --- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Unique product identifier |
| `name` | `TEXT` | `NOT NULL` | Product name (1–100 chars validated in app) |
| `stock` | `INTEGER` | `NOT NULL CHECK(stock >= 0)` | Quantity in stock |
| `price` | `REAL` | `NOT NULL CHECK(price > 0)` | Unit price in INR (`₹`) |
| `expiry_date` | `TEXT` | `NOT NULL` | Expiry date in `YYYY-MM-DD` format |

*(Note: Existing local `store.db` files created by earlier versions remain fully compatible without migration or data loss.)*

## Expiry Risk Classification Logic

For each product, `days_left = (expiry_date - today).days`:

| Condition | Risk Level | Display Badge |
| --- | --- | --- |
| `days_left < 0` | `Expired` | Expired (crimson pill badge) |
| `0 <= days_left <= 2` | `High` | High (orange-red pill badge) |
| `3 <= days_left <= 7` | `Medium` | Medium (amber pill badge) |
| `days_left > 7` | `Low` | Low (emerald pill badge) |
| Invalid / unreadable date | `Unknown` | Unknown (slate pill badge) |

Products are sorted so `Expired` and soonest-expiring items appear first, with `Unknown` dates placed at the bottom.

## Installation & Windows Setup

### Prerequisites

- Python 3.10 or newer (developed and tested on Python 3.11.1)
- `pip`

### Windows (PowerShell)

```powershell
# 1. Clone the repository
git clone https://github.com/<your-username>/SmartRetailAI.git
cd SmartRetailAI

# 2. Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt
```

## Database Initialization

Because `store.db` is excluded from Git, a fresh clone starts without a database file.

- **Automatic:** Running `python app.py` automatically creates `store.db` and the `products` table if they do not exist.
- **Manual initialization:**
  ```powershell
  python database.py
  ```
- **Optional sample data:** Populate 4 demo products covering `Expired`, `High`, `Medium`, and `Low` risk levels:
  ```powershell
  python insert_data.py
  ```
  If the table already contains records, `insert_data.py` skips seeding to avoid duplicates. Pass `--force` to append sample rows anyway:
  ```powershell
  python insert_data.py --force
  ```

## Running the Application

```powershell
python app.py
```

Then open your browser and visit:

- **Dashboard:** `http://127.0.0.1:5000/`
- **Add Product:** `http://127.0.0.1:5000/add`

Press `Ctrl+C` in the terminal to stop the server.

### Optional Environment Variables

No environment variables or `.env` file are required for local execution. For stronger session persistence or local development debugging, you may optionally set:

```powershell
# Persist Flask sessions across restarts
$env:SECRET_KEY = "your-random-secret-key"

# Enable Flask debug mode during local development (default is off)
$env:FLASK_DEBUG = "1"
```

## Application Workflow

1. Start the server (`python app.py`); `ensure_database()` initializes `store.db` if missing.
2. Open `/` to view summary metrics and inventory sorted by expiry urgency.
3. Click **Add New Product** (`/add`), enter product name, stock, price, and expiry date, and submit.
4. The server validates CSRF token and input values, stores the product in SQLite, flashes confirmation, and redirects to `/`.
5. Expired and high-risk items are flagged immediately at the top of the table so staff can prioritize them.
6. Click **Delete** on a product row and confirm the dialog; the browser sends a CSRF-protected `POST /delete/<id>` request, removes the record from SQLite, and refreshes the dashboard with a confirmation message.

## Sustainability Impact & SDG 12 Alignment

SmartRetailAI directly supports **United Nations Sustainable Development Goal 12 (Responsible Consumption and Production)** — specifically **Target 12.3** (halving per capita global food waste at the retail and consumer levels):

- **Early expiry visibility** helps retailers sell or donate near-expiry stock before it spoils.
- **Separation of expired vs. at-risk stock** prevents expired goods from being confused with items that can still be discounted and rescued.
- **Lightweight deployment** enables adoption by small local shops without expensive hardware or cloud subscriptions.

## Future Enhancements

- Edit/update existing product details (name, stock, price, expiry date).
- Server-side search, sorting, pagination, and date-range filters for large inventories.
- Category tagging and batch/supplier tracking.
- Automated email/SMS alerts for items entering High Risk or Expired status.
- User authentication and role-based access control (admin/staff).
- Waste analytics and historical markdown reporting.
- Data-driven demand forecasting / dynamic discount recommendations once sufficient sales history is collected.
- Migration path to PostgreSQL and production WSGI deployment (e.g., Gunicorn/Waitress).

## Author

- **Akshaya Kalva Subba**

