"""Interfaz Streamlit para el agente de videojuegos."""

from __future__ import annotations

import streamlit as st

from game_agent import answer, get_history
from persistence import (
    create_conversation,
    list_conversations,
    rename_conversation,
    sign_in,
    sign_up,
    verify_access_token,
)


st.set_page_config(page_title="Ludoteca IA", page_icon="🎮", layout="wide")


def clear_auth() -> None:
    for key in ("access_token", "refresh_token", "user_id", "email", "active_thread"):
        st.session_state.pop(key, None)


def auth_view() -> None:
    st.title("🎮 Ludoteca IA")
    st.caption("Un asistente sobre videojuegos, sus géneros, diseño y cultura.")
    mode = st.radio("Acceso", ["Iniciar sesión", "Crear cuenta"], horizontal=True)
    with st.form("auth_form", clear_on_submit=False):
        email = st.text_input("Correo electrónico")
        password = st.text_input("Contraseña", type="password")
        submit = st.form_submit_button(mode, type="primary", use_container_width=True)
    if not submit:
        return
    try:
        if mode == "Crear cuenta":
            result = sign_up(email.strip(), password)
            if result.get("access_token"):
                st.session_state.access_token = result["access_token"]
                st.session_state.refresh_token = result.get("refresh_token", "")
                st.session_state.user_id = result["user"]["id"]
                st.session_state.email = email.strip()
                st.rerun()
            st.success("Cuenta creada. Si Supabase solicita confirmación, revisa tu correo y luego inicia sesión.")
        else:
            result = sign_in(email.strip(), password)
            user = result["user"]
            st.session_state.access_token = result["access_token"]
            st.session_state.refresh_token = result.get("refresh_token", "")
            st.session_state.user_id = user["id"]
            st.session_state.email = user.get("email", email.strip())
            st.rerun()
    except Exception as exc:
        st.error(f"No se pudo completar el acceso: {exc}")


def conversation_view() -> None:
    uid = st.session_state.user_id
    with st.sidebar:
        st.title("🎮 Ludoteca IA")
        st.caption(st.session_state.email)
        if st.button("＋ Nueva conversación", use_container_width=True, type="primary"):
            thread_id = create_conversation(uid)
            st.session_state.active_thread = thread_id
            st.rerun()
        st.divider()
        st.subheader("Conversaciones")
        conversations = list_conversations(uid)
        for item in conversations:
            label = item["title"] or "Nueva conversación"
            if st.button(label[:48], key=f"thread-{item['thread_id']}", use_container_width=True):
                st.session_state.active_thread = item["thread_id"]
                st.rerun()
        st.divider()
        if st.button("Cerrar sesión", use_container_width=True):
            clear_auth()
            st.rerun()

    active = st.session_state.get("active_thread")
    if not active:
        st.title("¿Qué quieres explorar?")
        st.write("Pregunta sobre géneros, diseño de juegos o busca información externa actual.")
        return

    owned = {row["thread_id"] for row in conversations}
    if active not in owned:
        st.session_state.pop("active_thread", None)
        st.error("Esa conversación no está disponible para esta cuenta.")
        st.rerun()

    selected = next(row for row in conversations if row["thread_id"] == active)
    st.title(selected["title"] or "Nueva conversación")
    history = get_history(uid, active)
    for message in history:
        role = "assistant" if message["role"] == "assistant" else "user"
        with st.chat_message(role):
            st.markdown(message["content"])

    question = st.chat_input("Escribe tu pregunta sobre videojuegos...")
    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Consultando..." ):
                try:
                    response = answer(uid, active, question)
                    st.markdown(response)
                    if not selected["title"] or selected["title"] == "Nueva conversación":
                        rename_conversation(uid, active, question[:60])
                except Exception as exc:
                    st.error(f"No se pudo generar la respuesta: {exc}")
        st.rerun()


def main() -> None:
    if "access_token" not in st.session_state:
        auth_view()
        return
    try:
        user = verify_access_token(st.session_state.access_token)
        if user["id"] != st.session_state.user_id:
            raise ValueError("La sesión no coincide con el usuario activo.")
    except Exception:
        clear_auth()
        st.warning("Tu sesión expiró. Inicia sesión de nuevo.")
        st.rerun()
    conversation_view()


main()
