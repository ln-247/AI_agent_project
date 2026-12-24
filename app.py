from datetime import date
from html import escape
from pathlib import Path

import streamlit as st

from agent import (
    execute_tool,
    extract_email,
    run_with_stats,
    save_trace
)

from tools import create_db, get_courses


st.set_page_config(
    page_title="Вектор · Онлайн-школа",
    page_icon="↗",
    layout="wide"
)

st.html(Path(__file__).with_name("styles.css"))


# Состояние сессии

s = st.session_state

if "db" not in s:
    s.db = create_db()
    s.messages = []
    s.pending = None
    s.email = None


# Оформление курсов

labels = {
    "open": "Открыт набор",
    "running": "Идёт обучение",
    "finished": "Завершён"
}

marks = [
    "Py", "SQL", "K8s", "ML", "Git",
    "Σ", "AI", ">_", "Py+", "LLM"
]


# Окно с описанием курса

@st.dialog("Программа курса")
def details(course):
    st.subheader(course["title"])
    st.markdown(course["details"])


# Каталог

def catalog(chat_open):

    st.html("""
        <div class="hero">
            <small>ОНЛАЙН-ШКОЛА / ВЕКТОР</small>

            <div class="headline">
                Знания, которые<br>
                задают <em>направление.</em>
            </div>

            <div>
                Программирование, анализ данных
                и искусственный интеллект
            </div>
        </div>
    """)

    st.subheader("Каталог курсов")

    selected = st.radio(
        "Статус",
        ["Все", *labels.values()],
        horizontal=True,
        label_visibility="collapsed"
    )

    courses = get_courses(s.db)

    if selected != "Все":
        courses = [
            c for c in courses
            if labels[c["status"]] == selected
        ]

    n = 2 if chat_open else 3

    for i, c in enumerate(courses):

        if i % n == 0:
            cols = st.columns(n)

        with cols[i % n], st.container(
            border=True,
            key=f"course_{c['id']}"
        ):

            start = date.fromisoformat(
                c["start_date"]
            ).strftime("%d.%m.%Y")

            price = f"{c['price']:,}".replace(",", " ")

            st.html(f"""
                <div class="cover tone{i % 4}">
                    <b>{marks[c['id'] - 1]}</b>
                    <span>{labels[c['status']]}</span>
                </div>

                <div class="course-title">
                    {escape(c['title'])}
                </div>

                <div class="meta">
                    Старт {start} · 8 недель
                </div>

                <div class="price">
                    {price} ₽
                </div>
            """)

            if st.button(
                "Подробнее ↗",
                key=f"more_{c['id']}",
                use_container_width=True
            ):
                details(c)


# Поддержка

def support():

    st.subheader("Поддержка")

    if st.button("Новая сессия"):
        s.db.close()
        s.clear()
        st.rerun()

    st.caption(
        s.email or "Укажите email в первом вопросе о заказах."
    )

    # История переписки

    with st.container(height=390):

        if not s.messages:
            st.write(
                "Здравствуйте! 👋 Помогу найти заказ, "
                "оформить возврат или получить сертификат."
            )

        for msg in s.messages:

            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

                if "stats" in msg:
                    r = msg["stats"]

                    with st.expander("Статистика"):
                        st.caption(
                            f"Шагов {r['steps']} · "
                            f"Токенов {r['total_tokens'] or 0} · "
                            f"{r['duration']:.2f} с"
                        )

                        st.json(r["trace"])

    # Подтверждение операции

    p = s.pending

    if p:
        yes, no = st.columns(2)

        accepted = yes.button(
            "Подтвердить",
            type="primary"
        )

        rejected = no.button("Отменить")

        if accepted or rejected:

            result = execute_tool(
                p["call"],
                s.db,
                p["email"],
                confirm=lambda message: (
                    accepted and message == p["prompt"]
                )
            )

            s.messages.append({
                "role": "user",
                "content": (
                    "Подтверждаю" if accepted
                    else "Отменяю"
                )
            })

            s.messages.append({
                "role": "assistant",
                "content": result
            })

            save_trace({
                "event": "confirmation",
                "tool": p["call"]["function"]["name"],
                "prompt": p["prompt"],
                "accepted": accepted,
                "result": result
            })

            s.pending = None
            st.rerun()

    # Новый вопрос

    question = st.chat_input(
        "Задайте вопрос…",
        disabled=bool(p)
    )

    if question:

        email = extract_email(question)

        if "@" in question:

            if not email or not email.isascii():
                st.error(
                    "Проверьте адрес и укажите "
                    "один email латиницей."
                )
                return

            if s.email and email != s.email:
                st.warning(
                    "Для смены email начните новую сессию."
                )
                return

            s.email = email

        query = question

        if s.email and not email:
            query = f"Моя почта {s.email}. {question}"

        s.messages.append({
            "role": "user",
            "content": question
        })

        with st.spinner("Проверяю…"):
            result = run_with_stats(
                query,
                s.db,
                confirm=None,
                verbose=False
            )

        save_trace(result)

        answer = result["answer"]

        if isinstance(answer, dict):
            s.pending = answer
            answer = answer["prompt"]

        s.messages.append({
            "role": "assistant",
            "content": answer or "Нет ответа",
            "stats": result
        })

        st.rerun()


# Главная страница

logo, toggle = st.columns([3, 1])

logo.html(
    '<div class="brand"><i>↗</i> Вектор</div>'
)

opened = toggle.toggle(
    "Поддержка",
    value=True
)

if opened:

    left, right = st.columns([2, 1], gap="large")

    with left:
        catalog(True)

    with right, st.container(
        key="support",
        border=True
    ):
        support()

else:
    catalog(False)