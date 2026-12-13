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
    embedding VECTOR(1536) NOT NULL,
    UNIQUE (source, chunk_index)
);
CREATE INDEX IF NOT EXISTS game_chunks_embedding_idx
    ON public.game_chunks USING hnsw (embedding vector_cosine_ops);

-- La app accede a estas tablas mediante un rol de servidor. Nunca expongas
-- DATABASE_URL al navegador. Toda consulta a conversaciones filtra owner_id.
