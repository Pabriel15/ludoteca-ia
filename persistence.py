"""Autenticación Supabase y propiedad de conversaciones en PostgreSQL."""

from __future__ import annotations

import os
import uuid
from typing import Any

import httpx
from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
import streamlit as st


load_dotenv()


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Falta la variable de entorno {name}.")
    return value


def _auth_request(path: str, *, method: str = "POST", payload: dict[str, Any] | None = None,
                  token: str | None = None) -> dict[str, Any]:
    base = _required("SUPABASE_URL").rstrip("/")
    key = _required("SUPABASE_ANON_KEY")
    headers = {"apikey": key, "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = httpx.request(
        method, f"{base}/auth/v1/{path}", headers=headers, json=payload, timeout=20
    )
    if response.is_error:
        try:
            detail = response.json().get("msg") or response.json().get("message")
        except Exception:
            detail = response.text
        raise RuntimeError(detail or f"Supabase Auth respondió {response.status_code}.")
    return response.json()


def sign_up(email: str, password: str) -> dict[str, Any]:
    if len(password) < 8:
        raise ValueError("Usa una contraseña de al menos 8 caracteres.")
    return _auth_request("signup", payload={"email": email, "password": password})


def sign_in(email: str, password: str) -> dict[str, Any]:
    return _auth_request("token?grant_type=password", payload={"email": email, "password": password})


def verify_access_token(token: str) -> dict[str, Any]:
    return _auth_request("user", method="GET", token=token)


@st.cache_resource
def db_pool() -> ConnectionPool:
    url = _required("DATABASE_URL")
    pool = ConnectionPool(
        conninfo=url,
        min_size=1,
        max_size=8,
        kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": None},
        open=True,
    )
    with pool.connection() as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS public.conversations (
                thread_id UUID PRIMARY KEY,
                owner_id UUID NOT NULL,
                title TEXT NOT NULL DEFAULT 'Nueva conversación',
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS conversations_owner_updated_idx
            ON public.conversations (owner_id, updated_at DESC)
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS public.game_chunks (
                id BIGSERIAL PRIMARY KEY,
                source TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding VECTOR(384) NOT NULL,
                UNIQUE (source, chunk_index)
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS game_chunks_embedding_idx
            ON public.game_chunks USING hnsw (embedding vector_cosine_ops)
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS public.user_documents (
                id UUID PRIMARY KEY,
                owner_id UUID NOT NULL,
                filename TEXT NOT NULL,
                media_type TEXT NOT NULL,
                file_size BIGINT NOT NULL,
                sha256 CHAR(64) NOT NULL,
                original_file BYTEA NOT NULL,
                extracted_text TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                UNIQUE (owner_id, sha256)
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS user_documents_owner_created_idx
            ON public.user_documents (owner_id, created_at DESC)
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS public.user_document_chunks (
                id BIGSERIAL PRIMARY KEY,
                document_id UUID NOT NULL REFERENCES public.user_documents(id) ON DELETE CASCADE,
                chunk_index INTEGER NOT NULL,
                page_number INTEGER,
                content TEXT NOT NULL,
                embedding VECTOR(384) NOT NULL,
                UNIQUE (document_id, chunk_index)
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS user_document_chunks_embedding_idx
            ON public.user_document_chunks USING hnsw (embedding vector_cosine_ops)
        """)
        # Supabase Auth roles must not be able to read these private files through the Data API.
        conn.execute("ALTER TABLE public.user_documents ENABLE ROW LEVEL SECURITY")
        conn.execute("ALTER TABLE public.user_document_chunks ENABLE ROW LEVEL SECURITY")
        conn.execute("REVOKE ALL ON public.user_documents FROM anon, authenticated")
        conn.execute("REVOKE ALL ON public.user_document_chunks FROM anon, authenticated")
        conn.execute("REVOKE ALL ON SEQUENCE public.user_document_chunks_id_seq FROM anon, authenticated")
    return pool


def create_conversation(owner_id: str) -> str:
    thread_id = str(uuid.uuid4())
    with db_pool().connection() as conn:
        conn.execute(
            "INSERT INTO public.conversations (thread_id, owner_id) VALUES (%s, %s)",
            (thread_id, owner_id),
        )
    return thread_id


def list_conversations(owner_id: str) -> list[dict[str, Any]]:
    with db_pool().connection() as conn:
        rows = conn.execute(
            "SELECT thread_id::text, title, created_at, updated_at "
            "FROM public.conversations WHERE owner_id = %s ORDER BY updated_at DESC",
            (owner_id,),
        ).fetchall()
    return rows


def owns_conversation(owner_id: str, thread_id: str) -> bool:
    with db_pool().connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM public.conversations WHERE owner_id = %s AND thread_id = %s",
            (owner_id, thread_id),
        ).fetchone()
    return row is not None


def rename_conversation(owner_id: str, thread_id: str, title: str) -> None:
    with db_pool().connection() as conn:
        conn.execute(
            "UPDATE public.conversations SET title = %s, updated_at = now() "
            "WHERE owner_id = %s AND thread_id = %s",
            (title[:80], owner_id, thread_id),
        )


def touch_conversation(owner_id: str, thread_id: str) -> None:
    with db_pool().connection() as conn:
        conn.execute(
            "UPDATE public.conversations SET updated_at = now() "
            "WHERE owner_id = %s AND thread_id = %s",
            (owner_id, thread_id),
        )
