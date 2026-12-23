import sqlite3
from pathlib import Path


SHOP = Path(__file__).parent / "shop"
TODAY = "2026-12-15"
PAID_FROM = "2026-12-01"

def create_db():
    db = sqlite3.connect(":memory:", check_same_thread=False)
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

def refund_amount(order):
    if not order or order["status"] != "paid":
        return 0

    if order["start_date"] > TODAY:
        return order["amount"]

    if order["created_at"] >= PAID_FROM and order["progress_pct"] < 30:
        return order["amount"]

    return 0

def confirm_action(message):
    while True:
        answer = input(f"{message} (да/нет) ").strip().lower()

        if answer in ("да", "da", "дa", "dа", "lf"):
            return True

        if answer in ("нет", "net", "ytn"):
            return False

        print("Пожалуйста, введите «да» или «нет».")

def refund(db, email, order_id, confirm):
    if not email:
        return "Укажите email покупателя."

    order = get_order(db, email, order_id)

    if not order:
        return "Заказ не найден."

    if order["status"] == "refunded":
        return "Возврат уже оформлен."

    amount = refund_amount(order)

    if amount == 0:
        return "По правилам магазина возврат недоступен."

    if not confirm(f"Вернуть {amount} ₽ по заказу {order_id}?"):
        return "Возврат отменён."

    with db:
        db.execute("""
            INSERT INTO refunds (order_id, amount, created_at, reason)
            VALUES (?, ?, ?, ?)
        """, (order_id, amount, TODAY, "По запросу покупателя"))

        db.execute("""
            UPDATE orders SET status = 'refunded' WHERE id = ?
        """, (order_id,))

    return f"Возврат {amount} ₽ оформлен. Деньги поступят на карту за 5–10 рабочих дней."

def issue_certificate(db, email, order_id, confirm):
    if not email:
        return "Укажите email покупателя."

    order = get_order(db, email, order_id)

    if not order:
        return "Заказ не найден."

    certificate = db.execute(
        "SELECT created_at FROM certificates WHERE order_id = ?",
        (order_id,)
    ).fetchone()

    if certificate:
        return f"Сертификат уже выдан {certificate['created_at']}."

    if order["status"] != "paid":
        return "Сертификат доступен только по оплаченному заказу."

    if order["progress_pct"] < 80:
        return f"Пройдено {order['progress_pct']}%. Для сертификата нужно минимум 80%."

    if not confirm(f"Выдать сертификат по заказу {order_id}?"):
        return "Выдача отменена."

    with db:
        db.execute(
            "INSERT INTO certificates (order_id, created_at) VALUES (?, ?)",
            (order_id, TODAY)
        )

    return f"Сертификат по курсу «{order['title']}» выдан {TODAY}."

def get_courses(db):
    text = (SHOP / "courses.md").read_text(encoding="utf-8")

    descriptions = {}

    for section in text.split("\n## ")[1:]:
        title, _, body = section.partition("\n")
        descriptions[title.strip()] = body.strip()

    rows = db.execute("""
        SELECT id, title, price, start_date, status
        FROM courses
        ORDER BY CASE status
            WHEN 'open' THEN 1
            WHEN 'running' THEN 2
            ELSE 3
        END, start_date
    """)

    return [
        {
            **dict(row),
            "details": descriptions.get(row["title"], "")
        }
        for row in rows
    ]


if __name__ == "__main__":
    db = create_db()

    email = input("Введите email: ").strip().lower()

    while True:
        order_id = input("Номер заказа (Enter для выхода): ").strip().upper()

        if not order_id:
            break

        print(issue_certificate(db, email, order_id, confirm_action))

    db.close()