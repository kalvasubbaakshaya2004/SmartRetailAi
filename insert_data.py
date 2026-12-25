import sys
from datetime import date, timedelta

from database import get_db_connection, init_db


def get_sample_products(today=None):
    """Return sample products covering expired, high, medium, and low risk levels."""
    base_date = today or date.today()
    return [
        ("Yogurt", 25, 45, (base_date - timedelta(days=2)).strftime("%Y-%m-%d")),
        ("Bread", 50, 40, (base_date + timedelta(days=1)).strftime("%Y-%m-%d")),
        ("Milk", 100, 30, (base_date + timedelta(days=5)).strftime("%Y-%m-%d")),
        ("Rice", 200, 60, (base_date + timedelta(days=90)).strftime("%Y-%m-%d")),
    ]


def seed_sample_data(force=False, db_path=None):
    """Insert sample products when the table is empty (or when force=True)."""
    init_db(db_path)
    conn = get_db_connection(db_path)
    try:
        existing_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if existing_count > 0 and not force:
            print(
                f"Skipped seeding: database already contains {existing_count} product(s). "
                "Run with --force to append sample data anyway."
            )
            return 0

        products = get_sample_products()
        conn.executemany(
            """
            INSERT INTO products (name, stock, price, expiry_date)
            VALUES (?, ?, ?, ?)
            """,
            products,
        )
        conn.commit()
        print(f"Inserted {len(products)} sample products successfully.")
        return len(products)
    finally:
        conn.close()


if __name__ == "__main__":
    seed_sample_data(force="--force" in sys.argv[1:])
