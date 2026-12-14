-- Esquema base aplicado por la app. Para Supabase, ejecutar con el rol postgres.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS public.conversations (
    thread_id UUID PRIMARY KEY,
    owner_id UUID NOT NULL,
    title TEXT NOT NULL DEFAULT 'Nueva conversación',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS conversations_owner_updated_idx
    ON public.conversations (owner_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS public.game_chunks (
    id BIGSERIAL PRIMARY KEY,
    source TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding VECTOR(384) NOT NULL,
    UNIQUE (source, chunk_index)
);
CREATE INDEX IF NOT EXISTS game_chunks_embedding_idx
    ON public.game_chunks USING hnsw (embedding vector_cosine_ops);

-- Archivos privados por cuenta. Se conservan el original y el texto extraído;
-- la consulta semántica también queda aislada por owner_id en la aplicación.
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
);
CREATE INDEX IF NOT EXISTS user_documents_owner_created_idx
    ON public.user_documents (owner_id, created_at DESC);

CREATE TABLE IF NOT EXISTS public.user_document_chunks (
    id BIGSERIAL PRIMARY KEY,
    document_id UUID NOT NULL REFERENCES public.user_documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    page_number INTEGER,
    content TEXT NOT NULL,
    embedding VECTOR(384) NOT NULL,
    UNIQUE (document_id, chunk_index)
);
CREATE INDEX IF NOT EXISTS user_document_chunks_embedding_idx
    ON public.user_document_chunks USING hnsw (embedding vector_cosine_ops);

ALTER TABLE public.user_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_document_chunks ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.user_documents FROM anon, authenticated;
REVOKE ALL ON public.user_document_chunks FROM anon, authenticated;
REVOKE ALL ON SEQUENCE public.user_document_chunks_id_seq FROM anon, authenticated;

-- La app accede a estas tablas mediante un rol de servidor. Nunca expongas
-- DATABASE_URL al navegador. Toda consulta a conversaciones filtra owner_id.
