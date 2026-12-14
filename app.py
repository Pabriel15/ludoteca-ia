"""Interfaz Streamlit para el agente de videojuegos."""

from __future__ import annotations

import streamlit as st

from documents import get_user_document, list_user_documents, add_user_document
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
    for key in (
        "access_token", "refresh_token", "user_id", "email", "active_thread",
        "active_section", "document_upload_results", "document_uploader_version",
    ):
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


def documents_view(uid: str) -> None:
    st.title("Mis documentos")
    st.write("Sube PDF, TXT o Markdown para guardarlos de forma privada y consultarlos desde el chat.")
    st.caption("Límite: 5 MB por archivo y 10 documentos por cuenta. Los PDF escaneados sin texto seleccionable no se pueden indexar.")

    upload_version = st.session_state.get("document_uploader_version", 0)
    uploads = st.file_uploader(
        "Selecciona documentos",
        type=["pdf", "txt", "md"],
        accept_multiple_files=True,
        key=f"document_uploader_{upload_version}",
    )
    batch_too_large = bool(uploads) and sum(upload.size for upload in uploads) > 20 * 1024 * 1024
    if batch_too_large:
        st.warning("La carga total no puede superar 20 MB. Selecciona menos archivos.")
    if st.button(
        "Subir e indexar documentos",
        type="primary",
        disabled=not uploads or batch_too_large,
        key="index_user_documents",
    ):
        results = []
        for uploaded in uploads:
            try:
                with st.spinner(f"Indexando {uploaded.name}..."):
                    result = add_user_document(uid, uploaded.name, uploaded.getvalue())
                results.append({"filename": uploaded.name, **result})
            except ValueError as exc:
                results.append({"filename": uploaded.name, "error": str(exc)})
            except Exception:
                results.append({"filename": uploaded.name, "error": "No se pudo indexar. Revisa el archivo e inténtalo de nuevo."})
        st.session_state.document_upload_results = results
        st.session_state.document_uploader_version = upload_version + 1
        st.rerun()

    for result in st.session_state.pop("document_upload_results", []):
        filename = result["filename"]
        if result.get("error"):
            st.error(f"{filename}: {result['error']}")
        elif result["status"] == "duplicate":
            st.info(f"{filename}: este archivo ya está guardado en tu cuenta.")
        else:
            st.success(f"{filename}: guardado e indexado en {result['chunks']} fragmentos.")

    st.divider()
    st.subheader("Documentos guardados")
    documents = list_user_documents(uid)
    if not documents:
        st.info("Todavía no has subido documentos.")
        return

    def document_label(item: dict) -> str:
        size_mb = item["file_size"] / (1024 * 1024)
        return f"{item['filename']} · {item['chunks']} fragmentos · {size_mb:.2f} MB"

    selected_id = st.selectbox(
        "Elige un documento para verlo",
        options=[item["id"] for item in documents],
        format_func=lambda doc_id: document_label(next(row for row in documents if row["id"] == doc_id)),
    )
    selected = next(row for row in documents if row["id"] == selected_id)
    detail = get_user_document(uid, selected_id)
    if detail is None:
        st.warning("El documento ya no está disponible en esta cuenta.")
        return
    st.caption(f"Subido: {selected['created_at']:%Y-%m-%d %H:%M UTC}")
    st.download_button(
        "Descargar original",
        data=bytes(detail["original_file"]),
        file_name=selected["filename"],
        mime=selected["media_type"],
        key=f"download-document-{selected_id}",
    )
    preview = detail["extracted_text"]
    preview_limit = 40000
    st.text_area(
        "Texto extraído (vista previa)",
        value=preview[:preview_limit],
        height=280,
        disabled=True,
        key=f"preview-document-{selected_id}",
    )
    if len(preview) > preview_limit:
        st.caption("La vista previa muestra los primeros 40 000 caracteres. Descarga el original para verlo completo.")

    st.info("Para consultar estos archivos, vuelve a Chat y pregunta por su contenido. El agente buscará pasajes y citará el nombre del archivo y la página cuando esté disponible.")


def conversation_view() -> None:
    uid = st.session_state.user_id
    with st.sidebar:
        st.title("🎮 Ludoteca IA")
        st.caption(st.session_state.email)
        section = st.radio("Sección", ["Chat", "Mis documentos"], key="active_section")
        if section == "Chat":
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

    if section == "Mis documentos":
        documents_view(uid)
        return

    active = st.session_state.get("active_thread")
    if not active:
        st.title("¿Qué quieres explorar?")
        st.write("Pregunta sobre videojuegos, consulta tus documentos o busca información externa actual.")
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

    question = st.chat_input("Pregunta sobre videojuegos o tus documentos...")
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
