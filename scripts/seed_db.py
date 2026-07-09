"""Seed the chocolate.db database with sample data for testing."""

from __future__ import annotations
import logging
import sqlite3
import random
from datetime import datetime, timedelta
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "chocolate.db"

BRANDS = ["Dark Delight", "Milk Supreme", "White Dream", "Cocoa Valley", "Premium Choc"]
CATEGORIES = ["Dark Chocolate", "Milk Chocolate", "White Chocolate", "Assorted", "Organic"]
STORE_NAMES = ["Main Street", "Mall Branch", "Downtown", "Airport", "Online Store"]
CITIES = ["New York", "London", "Paris", "Tokyo", "Sydney"]
COUNTRIES = ["USA", "UK", "France", "Japan", "Australia"]
STORE_TYPES = ["Retail", "Online", "Wholesale", "Pop-up"]

FIRST_NAMES = ["Alice", "Bob", "Charlie", "Diana", "Eve", "Frank", "Grace", "Henry"]
LAST_NAMES = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis"]

PRODUCT_NAMES = [
    "Dark Chocolate 70%", "Milk Chocolate Bar", "White Chocolate Truffle",
    "Assorted Gift Box", "Organic Dark 85%", "Hazelnut Milk Chocolate",
    "Almond Dark Chocolate", "Caramel White Chocolate", "Vegan Dark 90%",
    "Sea Salt Dark Chocolate", "Coconut Milk Bar", "Orange Dark Chocolate",
    "Mint Dark Chocolate", "Strawberry White Chocolate", "Espresso Dark Chocolate",
]


def create_tables(conn: sqlite3.Connection) -> None:
    cursor = conn.cursor()
    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS dim_customers (
            customer_id INTEGER PRIMARY KEY,
            age INTEGER,
            gender TEXT,
            loyalty_member INTEGER DEFAULT 0,
            join_date TEXT
        );

        CREATE TABLE IF NOT EXISTS dim_products (
            product_id INTEGER PRIMARY KEY,
            product_name TEXT,
            brand TEXT,
            category TEXT,
            cocoa_percent REAL,
            weight_g REAL
        );

        CREATE TABLE IF NOT EXISTS dim_stores (
            store_id INTEGER PRIMARY KEY,
            store_name TEXT,
            city TEXT,
            country TEXT,
            store_type TEXT
        );

        CREATE TABLE IF NOT EXISTS fact_sales (
            order_id INTEGER PRIMARY KEY,
            order_date TEXT,
            product_id INTEGER,
            store_id INTEGER,
            customer_id INTEGER,
            quantity INTEGER,
            unit_price REAL,
            discount REAL,
            revenue REAL,
            cost REAL,
            profit REAL,
            FOREIGN KEY (product_id) REFERENCES dim_products(product_id),
            FOREIGN KEY (store_id) REFERENCES dim_stores(store_id),
            FOREIGN KEY (customer_id) REFERENCES dim_customers(customer_id)
        );

        CREATE INDEX IF NOT EXISTS idx_fact_sales_customer_id ON fact_sales(customer_id);
        CREATE INDEX IF NOT EXISTS idx_fact_sales_order_date ON fact_sales(order_date);
        CREATE INDEX IF NOT EXISTS idx_fact_sales_product_id ON fact_sales(product_id);
        CREATE INDEX IF NOT EXISTS idx_fact_sales_store_id ON fact_sales(store_id);

        CREATE TABLE IF NOT EXISTS daily_summary_insights (
            current_day TEXT PRIMARY KEY,
            revenue REAL,
            profit REAL,
            total_cost REAL,
            orders INTEGER,
            units INTEGER,
            unique_customers INTEGER,
            unique_products INTEGER
        );

        CREATE TABLE IF NOT EXISTS customers_insights (
            current_day TEXT PRIMARY KEY,
            customers_yesterday INTEGER,
            customers_current INTEGER,
            delta_customers INTEGER,
            delta_customers_pct REAL
        );

        CREATE TABLE IF NOT EXISTS products_insights (
            current_day TEXT,
            category TEXT,
            rank INTEGER,
            product_id INTEGER,
            revenue_yesterday REAL,
            revenue_current REAL,
            delta_revenue REAL,
            delta_revenue_pct REAL
        );

        CREATE TABLE IF NOT EXISTS stores_insights (
            current_day TEXT,
            category TEXT,
            rank INTEGER,
            store_id INTEGER,
            revenue_yesterday REAL,
            revenue_current REAL,
            delta_revenue REAL,
            delta_revenue_pct REAL
        );

        CREATE TABLE IF NOT EXISTS discounts_insights (
            current_day TEXT PRIMARY KEY,
            orders_yest_0pct INTEGER,
            orders_curr_0pct INTEGER,
            delta_orders_0pct INTEGER,
            revenue_yest_0pct REAL,
            revenue_curr_0pct REAL,
            delta_revenue_0pct REAL
        );

        CREATE TABLE IF NOT EXISTS kpi_dashboard (
            current_day TEXT PRIMARY KEY,
            revenue_yesterday REAL,
            revenue_current REAL,
            delta_revenue REAL,
            delta_revenue_pct REAL,
            profit_yesterday REAL,
            profit_current REAL,
            delta_profit REAL,
            delta_profit_pct REAL
        );

        CREATE TABLE IF NOT EXISTS alerts_insights (
            alert_id INTEGER PRIMARY KEY,
            current_day TEXT,
            severity TEXT,
            area TEXT,
            flag TEXT,
            detail TEXT,
            recommendation TEXT
        );
    """)
    conn.commit()
    logger.info("Tables created successfully")


def seed_data(conn: sqlite3.Connection) -> None:
    cursor = conn.cursor()

    customers = []
    for i in range(1, 101):
        age = random.randint(18, 75)
        gender = random.choice(["M", "F", "Other"])
        loyalty = 1 if random.random() < 0.3 else 0
        join_date = (datetime.now() - timedelta(days=random.randint(1, 730))).strftime("%Y-%m-%d")
        customers.append((i, age, gender, loyalty, join_date))
    cursor.executemany(
        "INSERT OR REPLACE INTO dim_customers VALUES (?, ?, ?, ?, ?)", customers
    )

    products = []
    for i in range(1, 16):
        name = PRODUCT_NAMES[i - 1]
        brand = random.choice(BRANDS)
        category = random.choice(CATEGORIES)
        cocoa = round(random.uniform(30, 99), 1)
        weight = random.choice([50, 70, 85, 100, 150, 200])
        products.append((i, name, brand, category, cocoa, weight))
    cursor.executemany(
        "INSERT OR REPLACE INTO dim_products VALUES (?, ?, ?, ?, ?, ?)", products
    )

    stores = []
    for i in range(1, 11):
        name = STORE_NAMES[i % len(STORE_NAMES)]
        city = random.choice(CITIES)
        country = COUNTRIES[CITIES.index(city)]
        stype = random.choice(STORE_TYPES)
        stores.append((i, f"{name} #{i}", city, country, stype))
    cursor.executemany(
        "INSERT OR REPLACE INTO dim_stores VALUES (?, ?, ?, ?, ?)", stores
    )

    sales = []
    for i in range(1, 501):
        days_ago = random.randint(0, 60)
        date = (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d")
        product_id = random.randint(1, 15)
        store_id = random.randint(1, 10)
        customer_id = random.randint(1, 100)
        quantity = random.randint(1, 20)
        unit_price = round(random.uniform(2.5, 25.0), 2)
        discount = round(random.uniform(0, 0.3), 2)
        revenue = round(quantity * unit_price * (1 - discount), 2)
        cost = round(quantity * unit_price * 0.6, 2)
        profit = round(revenue - cost, 2)
        sales.append((
            i, date, product_id, store_id, customer_id,
            quantity, unit_price, discount, revenue, cost, profit,
        ))
    cursor.executemany(
        """INSERT OR REPLACE INTO fact_sales
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        sales,
    )
    conn.commit()
    logger.info("Seed data inserted: 100 customers, 15 products, 10 stores, 500 sales")

    _seed_insights(cursor)
    conn.commit()
    logger.info("Insights tables seeded")


def _seed_insights(cursor: sqlite3.Cursor) -> None:
    today = datetime.now().strftime("%Y-%m-%d")
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    cursor.execute(
        """INSERT OR REPLACE INTO daily_summary_insights
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (today, 15230.50, 4569.15, 10661.35, 85, 420, 67, 14),
    )
    cursor.execute(
        """INSERT OR REPLACE INTO daily_summary_insights
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (yesterday, 14890.75, 4318.32, 10572.43, 82, 405, 65, 14),
    )

    cursor.execute(
        """INSERT OR REPLACE INTO customers_insights
           VALUES (?, ?, ?, ?, ?)""",
        (today, 65, 67, 2, 3.08),
    )

    for rank, pid in enumerate([5, 3, 8, 1, 12], 1):
        cat = random.choice(CATEGORIES)
        cursor.execute(
            """INSERT OR REPLACE INTO products_insights
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (today, cat, rank, pid, 1200.0, 1450.0, 250.0, 20.83),
        )

    for rank, sid in enumerate([2, 5, 1, 7, 3], 1):
        cat = random.choice(["Revenue", "Growth"])
        cursor.execute(
            """INSERT OR REPLACE INTO stores_insights
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (today, cat, rank, sid, 3500.0, 4200.0, 700.0, 20.0),
        )

    cursor.execute(
        """INSERT OR REPLACE INTO discounts_insights
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (today, 12, 10, -2, 2400.0, 2100.0, -300.0),
    )

    cursor.execute(
        """INSERT OR REPLACE INTO kpi_dashboard
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (today, 14890.75, 15230.50, 339.75, 2.28, 4318.32, 4569.15, 250.83, 5.81),
    )

    cursor.execute(
        """INSERT OR REPLACE INTO alerts_insights
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (1, today, "HIGH", "Revenue", "Unexpected drop",
         "Revenue decreased by 15% in NY store compared to weekly average",
         "Investigate NY store performance and check for stock issues"),
    )


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    try:
        create_tables(conn)
        seed_data(conn)
        logger.info("Database seeded successfully at %s", DB_PATH)
    finally:
        conn.close()


if __name__ == "__main__":
    main()