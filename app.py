import streamlit as st

from agent import run_with_stats, execute_tool, save_trace
from tools import create_db


st.set_page_config(
    page_title="Поддержка магазина курсов",
    page_icon="🎓"
)

st.title("🎓 Поддержка онлайн-школы")
st.caption("Заказы · Возвраты · Сертификаты")


# Состояние пользовательской сессии

if "db" not in st.session_state:
    st.session_state.db = create_db()

if "messages" not in st.session_state:
    st.session_state.messages = []

if "pending" not in st.session_state:
    st.session_state.pending = None


# Боковая панель

with st.sidebar:
    st.header("О помощнике")

    st.write(
        "Я помогу найти ваши заказы, узнать прогресс "
        "обучения, оформить возврат или получить сертификат."
    )

    st.info(
        "Для поиска заказов укажите email "
        "в тексте вопроса."
    )

    if st.button("Новая сессия", use_container_width=True):
        st.session_state.db.close()
        st.session_state.clear()
        st.rerun()


# История сообщений

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

        if "stats" in message:
            stats = message["stats"]

            with st.expander("Статистика выполнения"):
                col1, col2, col3 = st.columns(3)

                col1.metric("Шаги", stats["steps"])
                col2.metric("Токены", stats["total_tokens"])
                col3.metric("Время", f'{stats["duration"]:.2f} с')

                st.json(stats["trace"])


# Подтверждение действия

if st.session_state.pending:
    pending = st.session_state.pending

    col1, col2 = st.columns(2)

    accepted = col1.button(
        "Подтвердить",
        type="primary",
        use_container_width=True
    )

    rejected = col2.button(
        "Отменить",
        use_container_width=True
    )

    if accepted or rejected:
        st.session_state.messages.append({
            "role": "user",
            "content": "Подтверждаю" if accepted else "Отменить"
        })
        result = execute_tool(
            pending["call"],
            st.session_state.db,
            pending["email"],
            confirm=lambda message: (
                accepted and message == pending["prompt"]
            )
        )

        st.session_state.messages.append({
            "role": "assistant",
            "content": result
        })

        st.session_state.pending = None
        st.rerun()


# Новый вопрос

question = st.chat_input(
    "Введите ваш вопрос...",
    disabled=st.session_state.pending is not None
)

if question:
    st.session_state.messages.append({
        "role": "user",
        "content": question
    })

    with st.chat_message("user"):
        st.markdown(question)

    with st.spinner("Обрабатываю запрос..."):
        result = run_with_stats(
            question,
            st.session_state.db,
            confirm=None,
            verbose=False
        )

    save_trace(result)

    answer = result["answer"]

    if isinstance(answer, dict):
        st.session_state.pending = answer
        answer = answer["prompt"]

    st.session_state.messages.append({
        "role": "assistant",
        "content": answer or "Не удалось получить ответ.",
        "stats": result
    })

    st.rerun()