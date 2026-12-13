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
    records = []
    for path in files:
        text = path.read_text(encoding="utf-8").strip()
        for index, chunk in enumerate(SPLITTER.split_text(text)):
            records.append((path.name, index, chunk))
    vectors = get_embeddings().embed_documents([chunk for _, _, chunk in records])
    with db_pool().connection() as conn:
        conn.execute("DELETE FROM public.game_chunks")
        for (source, index, chunk), vector in zip(records, vectors, strict=True):
            conn.execute(
                "INSERT INTO public.game_chunks (source, chunk_index, content, embedding) "
                "VALUES (%s, %s, %s, %s::vector)",
                (source, index, chunk, as_vector(vector)),
            )
    print(f"Indexados {len(records)} fragmentos desde {len(files)} archivos.")


if __name__ == "__main__":
    main()
