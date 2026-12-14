"""Carga, almacenamiento y búsqueda privada de documentos de usuario."""

from __future__ import annotations

import hashlib
import io
import re
import uuid
from pathlib import PurePosixPath
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from embeddings import as_vector, get_embeddings
from persistence import db_pool


MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_DOCUMENTS_PER_USER = 10
MAX_PDF_PAGES = 250
MAX_EXTRACTED_CHARS = 500_000
SPLITTER = RecursiveCharacterTextSplitter(
    chunk_size=800,
    chunk_overlap=120,
    separators=["\n## ", "\n### ", "\n\n", "\n", ". ", " "],
)


def _safe_filename(filename: str) -> str:
    name = PurePosixPath(filename.replace("\\", "/")).name.strip()
    name = re.sub(r"[\x00-\x1f\x7f]", "_", name)
    if not name or name in {".", ".."}:
        raise ValueError("El archivo no tiene un nombre válido.")
    return name[:240]


def _extract_chunks(filename: str, data: bytes) -> tuple[str, list[dict[str, Any]]]:
    extension = PurePosixPath(filename).suffix.lower()
    if extension == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(data), strict=False)
            if len(reader.pages) > MAX_PDF_PAGES:
                raise ValueError(f"El PDF supera el límite de {MAX_PDF_PAGES} páginas.")
            pages = [(index + 1, page.extract_text() or "") for index, page in enumerate(reader.pages)]
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("No se pudo leer el PDF. Comprueba que el archivo no esté dañado.") from exc
        extracted = "\n\n".join(text.strip() for _, text in pages if text.strip())
        if not extracted.strip():
            raise ValueError("El PDF no contiene texto extraíble; los PDF escaneados no están soportados.")
        chunks = [
            {"content": chunk, "page_number": page_number}
            for page_number, text in pages
            for chunk in SPLITTER.split_text(text.strip())
            if chunk.strip()
        ]
    elif extension in {".txt", ".md"}:
        try:
            extracted = data.decode("utf-8-sig").strip()
        except UnicodeDecodeError as exc:
            raise ValueError("El archivo de texto debe estar codificado en UTF-8.") from exc
        if not extracted:
            raise ValueError("El documento está vacío.")
        chunks = [
            {"content": chunk, "page_number": None}
            for chunk in SPLITTER.split_text(extracted)
            if chunk.strip()
        ]
    else:
        raise ValueError("Formato no admitido. Sube archivos PDF, TXT o Markdown (.md).")

    if not chunks:
        raise ValueError("No se pudo extraer texto consultable del documento.")
    return extracted, chunks


def add_user_document(owner_id: str, filename: str, data: bytes) -> dict[str, Any]:
    """Indexa un archivo y lo asocia exclusivamente a la cuenta autenticada."""
    safe_name = _safe_filename(filename)
    if not data:
        raise ValueError("El archivo está vacío.")
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("Cada archivo puede pesar como máximo 5 MB.")

    file_hash = hashlib.sha256(data).hexdigest()
    document_id = str(uuid.uuid4())

    with db_pool().connection() as conn:
        existing = conn.execute(
            "SELECT id::text FROM public.user_documents WHERE owner_id = %s AND sha256 = %s",
            (owner_id, file_hash),
        ).fetchone()
        if existing:
            return {"status": "duplicate", "id": existing["id"], "filename": safe_name}
        count = conn.execute(
            "SELECT count(*) AS total FROM public.user_documents WHERE owner_id = %s",
            (owner_id,),
        ).fetchone()["total"]
        if count >= MAX_DOCUMENTS_PER_USER:
            raise ValueError(f"Cada cuenta puede guardar hasta {MAX_DOCUMENTS_PER_USER} documentos.")

    extracted, chunks = _extract_chunks(safe_name, data)
    if len(extracted) > MAX_EXTRACTED_CHARS:
        raise ValueError("El documento supera el límite de 500 000 caracteres extraídos.")
    vectors = get_embeddings().embed_documents([item["content"] for item in chunks])

    with db_pool().connection() as conn, conn.transaction():
        existing = conn.execute(
            "SELECT id::text FROM public.user_documents WHERE owner_id = %s AND sha256 = %s",
            (owner_id, file_hash),
        ).fetchone()
        if existing:
            return {"status": "duplicate", "id": existing["id"], "filename": safe_name}

        count = conn.execute(
            "SELECT count(*) AS total FROM public.user_documents WHERE owner_id = %s",
            (owner_id,),
        ).fetchone()["total"]
        if count >= MAX_DOCUMENTS_PER_USER:
            raise ValueError(f"Cada cuenta puede guardar hasta {MAX_DOCUMENTS_PER_USER} documentos.")

        inserted = conn.execute(
            "INSERT INTO public.user_documents "
            "(id, owner_id, filename, media_type, file_size, sha256, original_file, extracted_text) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (owner_id, sha256) DO NOTHING RETURNING id::text",
            (document_id, owner_id, safe_name, _media_type(safe_name), len(data),
             file_hash, data, extracted),
        ).fetchone()
        if not inserted:
            existing = conn.execute(
                "SELECT id::text FROM public.user_documents WHERE owner_id = %s AND sha256 = %s",
                (owner_id, file_hash),
            ).fetchone()
            return {"status": "duplicate", "id": existing["id"], "filename": safe_name}

        for index, (item, vector) in enumerate(zip(chunks, vectors, strict=True)):
            conn.execute(
                "INSERT INTO public.user_document_chunks "
                "(document_id, chunk_index, page_number, content, embedding) "
                "VALUES (%s, %s, %s, %s, %s::vector)",
                (document_id, index, item["page_number"], item["content"], as_vector(vector)),
            )

    return {"status": "created", "id": document_id, "filename": safe_name, "chunks": len(chunks)}


def _media_type(filename: str) -> str:
    extension = PurePosixPath(filename).suffix.lower()
    return {".pdf": "application/pdf", ".md": "text/markdown", ".txt": "text/plain"}[extension]


def list_user_documents(owner_id: str) -> list[dict[str, Any]]:
    with db_pool().connection() as conn:
        return conn.execute(
            "SELECT d.id::text, d.filename, d.media_type, d.file_size, d.created_at, "
            "count(c.chunk_index)::int AS chunks "
            "FROM public.user_documents d "
            "LEFT JOIN public.user_document_chunks c ON c.document_id = d.id "
            "WHERE d.owner_id = %s "
            "GROUP BY d.id ORDER BY d.created_at DESC",
            (owner_id,),
        ).fetchall()


def get_user_document(owner_id: str, document_id: str) -> dict[str, Any] | None:
    with db_pool().connection() as conn:
        return conn.execute(
            "SELECT id::text, filename, media_type, file_size, original_file, extracted_text, created_at "
            "FROM public.user_documents WHERE owner_id = %s AND id = %s",
            (owner_id, document_id),
        ).fetchone()


def search_user_documents(owner_id: str, question: str, limit: int = 4) -> list[dict[str, Any]]:
    vector = as_vector(get_embeddings().embed_query(question))
    with db_pool().connection() as conn:
        return conn.execute(
            "SELECT d.filename, c.chunk_index, c.page_number, c.content, "
            "1 - (c.embedding <=> %s::vector) AS similarity "
            "FROM public.user_document_chunks c "
            "JOIN public.user_documents d ON d.id = c.document_id "
            "WHERE d.owner_id = %s "
            "ORDER BY c.embedding <=> %s::vector LIMIT %s",
            (vector, owner_id, vector, limit),
        ).fetchall()
