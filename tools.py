import sqlite3
from pathlib import Path


SHOP = Path(__file__).parent / "shop"


def create_db():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row

    sql = (SHOP / "shop.sql").read_text(encoding="utf-8")
    db.executescript(sql)
    db.execute("PRAGMA foreign_keys = ON")

    return db

def find_orders(db, email):
    rows = db.execute("""
        SELECT o.id
        FROM orders o
        JOIN customers c ON c.id = o.customer_id
        WHERE c.email = ?
        ORDER BY o.id
    """, (email,))

    return [row["id"] for row in rows]

def get_order(db, email, order_id):
    row = db.execute("""
        SELECT o.id, k.title, o.status, o.amount,
               o.progress_pct, o.created_at, k.start_date
        FROM orders o
        JOIN customers c ON c.id = o.customer_id
        JOIN courses k ON k.id = o.course_id
        WHERE c.email = ? AND o.id = ?
    """, (email, order_id)).fetchone()

    return dict(row) if row else None

if __name__ == "__main__":
    db = create_db()

    email = input("Введите email: ").strip().lower()

    if email:
        orders = find_orders(db, email)

        if not orders:
            print("Заказы не найдены")

        for order_id in orders:
            print(get_order(db, email, order_id))

    db.close()