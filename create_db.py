"""Step 2: Build a small shop database (shop.db) for the SQL benchmark.
Uses a fixed random seed, so everyone who runs this gets the exact same data.
"""

import sqlite3
import random
from datetime import date, timedelta

random.seed(42)
DB = "shop.db"

CITIES = {
    "Boston": "Northeast",
    "New York": "Northeast",
    "Chicago": "Midwest",
    "Detroit": "Midwest",
    "Austin": "South",
    "Miami": "South",
    "Seattle": "West",
    "San Francisco": "West",
}
CATEGORIES = {
    "Electronics": (50, 800),
    "Books": (10, 40),
    "Home": (20, 200),
    "Clothing": (15, 120),
    "Sports": (25, 300),
}
FIRST = [
    "Ava",
    "Liam",
    "Maya",
    "Noah",
    "Priya",
    "Ethan",
    "Sofia",
    "Arjun",
    "Zoe",
    "Lucas",
]
LAST = [
    "Smith",
    "Patel",
    "Garcia",
    "Chen",
    "Johnson",
    "Kim",
    "Brown",
    "Singh",
    "Lopez",
    "Davis",
]


def random_date(start, end):
    return start + timedelta(days=random.randint(0, (end - start).days))


conn = sqlite3.connect(DB)
cur = conn.cursor()

cur.executescript("""
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    name TEXT, city TEXT, region TEXT, signup_date TEXT
);
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    product_name TEXT, category TEXT, price REAL
);
CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER REFERENCES customers(customer_id),
    order_date TEXT,
    status TEXT  -- 'completed', 'cancelled' or 'refunded'
);
CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id INTEGER REFERENCES orders(order_id),
    product_id INTEGER REFERENCES products(product_id),
    quantity INTEGER, unit_price REAL
);
""")

# 200 customers
for cid in range(1, 201):
    city = random.choice(list(CITIES))
    cur.execute(
        "INSERT INTO customers VALUES (?,?,?,?,?)",
        (
            cid,
            f"{random.choice(FIRST)} {random.choice(LAST)}",
            city,
            CITIES[city],
            random_date(date(2024, 1, 1), date(2025, 12, 31)).isoformat(),
        ),
    )

# 30 products
prices = {}
for pid in range(1, 31):
    cat = random.choice(list(CATEGORIES))
    price = round(random.uniform(*CATEGORIES[cat]), 2)
    prices[pid] = price
    cur.execute(
        "INSERT INTO products VALUES (?,?,?,?)", (pid, f"{cat} Item {pid}", cat, price)
    )

# 1,500 orders with 1-4 items each
item_id = 1
for oid in range(1, 1501):
    status = random.choices(
        ["completed", "cancelled", "refunded"], weights=[85, 10, 5]
    )[0]
    cur.execute(
        "INSERT INTO orders VALUES (?,?,?,?)",
        (
            oid,
            random.randint(1, 200),
            random_date(date(2025, 1, 1), date(2026, 11, 30)).isoformat(),
            status,
        ),
    )
    for _ in range(random.randint(1, 4)):
        pid = random.randint(1, 30)
        cur.execute(
            "INSERT INTO order_items VALUES (?,?,?,?,?)",
            (item_id, oid, pid, random.randint(1, 3), prices[pid]),
        )
        item_id += 1

conn.commit()
for table in ["customers", "products", "orders", "order_items"]:
    count = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"{table}: {count} rows")
conn.close()
print(f"Done! Database saved as {DB}")

## How they connect: a customer places orders, each order has items, and each item is a product.
