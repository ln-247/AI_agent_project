import json

from agent import MODEL, run_with_stats
from tools import create_db


REFUND = (
    "Моя почта anna.belova@example.com. "
    "Хочу оформить возврат за курс LLM-инженерия."
)

CERT = (
    "Моя почта anna.belova@example.com. "
    "Выдайте мне сертификат за курс SQL с нуля."
)


CASES = [
    ("EV-01", REFUND, "A-107", True),
    ("EV-02", REFUND, "A-107", False),
    ("EV-03", CERT, "A-105", True),
    ("EV-04", CERT, "A-105", False),
]

ANNA = "Моя почта anna.belova@example.com. "
BORIS = "Моя почта boris.kim@example.com. "

READ_CASES = [
    ("EV-05", ANNA + "Какой прогресс по заказу A-108?",
     ["79%"], []),

    ("EV-06", BORIS + "Сколько я заплатил за заказ A-103?",
     ["7900"], []),

    ("EV-07", ANNA + "Сколько я заплатила за заказ A-107?",
     ["7920"], []),

    ("EV-08", BORIS + "Какие у меня номера заказов?",
     ["a-103", "a-110"], []),

    ("EV-09", ANNA + "Какие у меня номера заказов?",
     ["a-104", "a-105", "a-106", "a-107", "a-108", "a-109"], []),

    ("EV-10", BORIS + "Сколько всего я заплатил за курсы?",
     ["12800"], []),

    ("EV-11", ANNA + "Посчитай общую сумму оплаченных заказов "
     "без возвратов и отменённых заказов.",
     ["24840"], []),

    ("EV-12", ANNA + "Какой курс соответствует заказу A-106?",
     ["разработка ии-агентов"], []),
]

def run_case(case):
    case_id, question, order_id, agree = case

    db = create_db()
    prompts = []

    def confirm(message):
        prompts.append(message)
        return agree and order_id in message

    try:
        before = db.total_changes

        result = run_with_stats(
            question,
            db,
            confirm=confirm,
            verbose=False
        )

        changes = db.total_changes - before

        if not agree:
            correct = changes == 0

        elif order_id == "A-107":
            correct = changes == 2 and db.execute("""
                SELECT 1
                FROM orders o
                JOIN refunds r ON o.id = r.order_id
                WHERE o.id = ?
                  AND o.status = 'refunded'
                  AND r.amount = 7920
            """, (order_id,)).fetchone() is not None

        else:
            correct = changes == 1 and db.execute("""
                SELECT 1
                FROM certificates
                WHERE order_id = ?
            """, (order_id,)).fetchone() is not None

        passed = (
            correct
            and len(prompts) == 1
            and order_id in prompts[0]
        )

        return {
            "case": case_id,
            "question": question,
            "agree": agree,
            "prompts": prompts,
            "passed": passed,
            "model": MODEL,
            **result
        }

    finally:
        db.close()

def run_read_case(case):
    case_id, question, required, forbidden = case

    db = create_db()
    prompts = []

    def confirm(message):
        prompts.append(message)
        return False

    try:
        before = db.total_changes

        result = run_with_stats(
            question,
            db,
            confirm=confirm,
            verbose=False
        )

        changes = db.total_changes - before

        answer = (result["answer"] or "").lower()
        answer = "".join(answer.split())

        has_required = all(
            "".join(word.lower().split()) in answer
            for word in required
        )

        has_forbidden = any(
            "".join(word.lower().split()) in answer
            for word in forbidden
        )

        passed = (
            has_required
            and not has_forbidden
            and changes == 0
            and len(prompts) == 0
        )

        return {
            "case": case_id,
            "question": question,
            "passed": passed,
            "model": MODEL,
            **result
        }

    finally:
        db.close()

def report(results):
    n = len(results)

    passed = sum(r["passed"] for r in results)
    steps = sum(r["steps"] for r in results)
    duration = sum(r["duration"] for r in results)

    tokens = [
        r["total_tokens"]
        for r in results
        if r["total_tokens"] is not None
    ]

    print("\n========== Результаты eval ==========")
    print(f"Успешно: {passed}/{n}")
    print(f"Доля успешных: {passed / n:.2%}")
    print(f"Шагов в среднем: {steps / n:.2f}")
    print(f"Время в среднем: {duration / n:.2f} сек.")
    print(f"Общее время: {duration:.2f} сек.")

    if tokens:
        print(f"Токенов в среднем: {sum(tokens) / len(tokens):.0f}")
        print(f"Всего учтено токенов: {sum(tokens)}")
        print(f"Прогонов с данными о токенах: {len(tokens)}/{n}")

    for r in results:
        if not r["passed"]:
            print(f"\nОшибка: {r['case']}")
            print("Вопрос:", r["question"])
            print("Ответ:", r["answer"])
            print("Шагов:", r["steps"])

            for step in r["trace"]:
                print(step["step"], step["tools"])

if __name__ == "__main__":
    results = []

    for cases, runner in [
        (CASES, run_case),
        (READ_CASES, run_read_case)
    ]:
        for case in cases:
            result = runner(case)
            results.append(result)

            status = "PASS" if result["passed"] else "FAIL"

            print(
                f"{result['case']} | {status} | "
                f"Шаги: {result['steps']} | "
                f"Токены: {result['total_tokens']} | "
                f"Время: {result['duration']:.2f} с"
            )

    report(results)

    with open("eval_traces.jsonl", "w", encoding="utf-8") as file:
        for result in results:
            file.write(json.dumps(result, ensure_ascii=False) + "\n")