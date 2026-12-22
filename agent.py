import json
import os
import urllib.request
import re
from dotenv import load_dotenv

from tools import create_db, find_orders, get_order


load_dotenv()

URL = os.environ["URL"]
TOKEN = os.environ["TOKEN"]
MODEL = os.environ["model"]

def chat(messages, tools=None):
    body = {
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
        "max_tokens": 512
    }

    if tools:
        body["tools"] = tools

    request = urllib.request.Request(
        URL,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json"
        }
    )

    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "find_orders",
            "description": "Получить список заказов текущего покупателя",
            "parameters": {
                "type": "object",
                "properties": {}
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_order",
            "description": "Получить подробную информацию о заказе по его номеру",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "Номер заказа, например A-101"
                    }
                },
                "required": ["order_id"]
            }
        }
    }
]

SYSTEM_PROMPT = """
Ты агент поддержки магазина онлайн-курсов.
Отвечай на русском языке.

Для поиска заказов используй инструмент find_orders.
Для получения информации о конкретном заказе используй get_order.
Если покупатель не указал email, запроси его перед поиском заказов.
Не придумывай информацию о заказах.

На вопросы, не связанные с заказами и курсами,
отвечай "Здравствуйте! 😊 Я могу помочь только с вопросами о курсах и заказах. 
По вашему вопросу лучше обратиться в службу поддержки. Напишите на support@example.com."
Будь вежливым и дружелюбным, но не придумывай информацию о заказах и курсах.
Не забывай здороваться в начале беседы.
"""

def extract_email(question):
    emails = set(re.findall(
        r"[\w.+-]+@[\w.-]+\.[a-z]{2,}",
        question.lower()
    ))

    return emails.pop() if len(emails) == 1 else None

def execute_tool(call, db, email):
    name = call["function"]["name"]
    args = json.loads(call["function"]["arguments"])

    if not email:
        return "Необходимо уточнить email покупателя"

    if name == "find_orders":
        return find_orders(db, email)

    if name == "get_order":
        order = get_order(db, email, args["order_id"])
        return order or "Заказ не найден"

    return "Неизвестный инструмент"

def run_agent(question, db, max_steps=5):

    email = extract_email(question)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question}
    ]

    for step in range(max_steps):

        response = chat(messages, TOOLS)
        message = response["choices"][0]["message"]

        messages.append(message)

        calls = message.get("tool_calls")

        if not calls:
            return message.get("content")

        for call in calls:

            result = execute_tool(call, db, email)

            print("Инструмент:", call["function"]["name"])
            print("Результат:", result)

            messages.append({
                "role": "tool",
                "tool_call_id": call["id"],
                "content": json.dumps(result, ensure_ascii=False)
            })

    return "Превышено допустимое количество шагов."

if __name__ == "__main__":
    db = create_db()

    question = input("Ваш вопрос: ")

    answer = run_agent(question, db)

    print("Ответ агента:", answer)

    db.close()