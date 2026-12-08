import sqlite3

conn = sqlite3.connect("gold_store.db", check_same_thread=False)
cursor = conn.cursor()

def init_db():
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        lang TEXT DEFAULT 'ru'
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        op_type TEXT,
        item_ref TEXT,
        item_name TEXT,
        price_uzs INTEGER,
        payment_method TEXT,
        customer_name TEXT,
        phone TEXT,
        tg_username TEXT,
        lang TEXT,
        created_at TEXT
    )
    """)
    conn.commit()

def set_user_lang(user_id: int, lang: str):
    cursor.execute("INSERT OR REPLACE INTO users (user_id, lang) VALUES (?, ?)", (user_id, lang))
    conn.commit()

def get_user_lang(user_id: int) -> str:
    res = cursor.execute("SELECT lang FROM users WHERE user_id = ?", (user_id,)).fetchone()
    return res[0] if res else "ru"

def add_order(op_type, item_ref, item_name, price_uzs, payment_method, customer_name, phone, tg_username, lang, created_at):
    cursor.execute(
        "INSERT INTO orders (op_type, item_ref, item_name, price_uzs, payment_method, customer_name, phone, tg_username, lang, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (op_type, item_ref, item_name, price_uzs, payment_method, customer_name, phone, tg_username, lang, created_at),
    )
    conn.commit()
    return cursor.lastrowid

def get_order_by_id(order_id: int):
    return cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()

def get_orders_between(since: str, now_str: str):
    return cursor.execute("SELECT * FROM orders WHERE created_at >= ? AND created_at <= ?", (since, now_str)).fetchall()
def init_cart_table():
    conn = sqlite3.connect("gold_store.db")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS cart (
            user_id INTEGER,
            item_ref TEXT,
            qty INTEGER DEFAULT 1,
            PRIMARY KEY (user_id, item_ref)
        )
    """)
    conn.commit()
    conn.close()

init_cart_table()

def add_to_cart(user_id: int, item_ref: str, delta: int = 1):
    conn = sqlite3.connect("gold_store.db")
    cur = conn.cursor()
    cur.execute("SELECT qty FROM cart WHERE user_id = ? AND item_ref = ?", (user_id, item_ref))
    row = cur.fetchone()
    if row:
        new_qty = row[0] + delta
        if new_qty <= 0:
            cur.execute("DELETE FROM cart WHERE user_id = ? AND item_ref = ?", (user_id, item_ref))
        else:
            cur.execute("UPDATE cart SET qty = ? WHERE user_id = ? AND item_ref = ?", (new_qty, user_id, item_ref))
    elif delta > 0:
        cur.execute("INSERT INTO cart (user_id, item_ref, qty) VALUES (?, ?, ?)", (user_id, item_ref, delta))
    conn.commit()
    conn.close()

def get_cart(user_id: int) -> list:
    conn = sqlite3.connect("gold_store.db")
    cur = conn.cursor()
    cur.execute("SELECT item_ref, qty FROM cart WHERE user_id = ?", (user_id,))
    rows = cur.fetchall()
    conn.close()
    return rows

def clear_cart(user_id: int):
    conn = sqlite3.connect("gold_store.db")
    cur = conn.cursor()
    cur.execute("DELETE FROM cart WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()