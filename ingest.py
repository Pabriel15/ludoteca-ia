"""Indexa archivos Markdown y texto de knowledge_base/ en Supabase pgvector."""

from __future__ import annotations

from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter

from embeddings import as_vector, get_embeddings
from persistence import db_pool


BASE = Path(__file__).parent / "knowledge_base"
SPLITTER = RecursiveCharacterTextSplitter(
    chunk_size=800,
    chunk_overlap=120,
    separators=["\n## ", "\n### ", "\n\n", "\n", ". ", " "],
)


def main() -> None:
    files = sorted([*BASE.glob("*.md"), *BASE.glob("*.txt")])
    if not files:
        raise SystemExit(f"No hay archivos .md o .txt en {BASE}")
    total_chunks = 0
    for path in files:
        text = path.read_text(encoding="utf-8").strip()
        chunks = SPLITTER.split_text(text)
        vectors = get_embeddings().embed_documents(chunks)
        with db_pool().connection() as conn, conn.transaction():
            # Retira solo fragmentos sobrantes de este archivo si fue acortado.
            # No borra las fuentes de conocimiento de otros documentos.
            conn.execute(
                "DELETE FROM public.game_chunks WHERE source = %s AND chunk_index >= %s",
                (path.name, len(chunks)),
            )
            for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
                conn.execute(
                    "INSERT INTO public.game_chunks (source, chunk_index, content, embedding) "
                    "VALUES (%s, %s, %s, %s::vector) "
                    "ON CONFLICT (source, chunk_index) DO UPDATE "
                    "SET content = EXCLUDED.content, embedding = EXCLUDED.embedding",
                    (path.name, index, chunk, as_vector(vector)),
                )
        total_chunks += len(chunks)
    print(f"Indexados {total_chunks} fragmentos desde {len(files)} archivos.")


if __name__ == "__main__":
    main()
