# Ludoteca IA

Agente web en español para consultar una guía de videojuegos. Usa LangChain, recuperación aumentada por búsqueda (RAG), una herramienta externa, inicio de sesión y memoria de conversación persistente.

**Estado:** código publicado en GitHub. El despliegue y las pruebas en producción quedan pendientes de configurar las claves de OpenAI y el proyecto de Supabase.

## Arquitectura

```mermaid
flowchart LR
  U[Usuario] --> UI[Interfaz Streamlit]
  UI --> AUTH[Autenticación Supabase]
  UI --> META[Conversaciones filtradas por usuario]
  UI --> AG[Agente LangChain create_agent]
  AG --> RAG[Herramienta RAG]
  RAG --> V[(Supabase Postgres con pgvector)]
  AG --> W[API de Wikipedia]
  AG --> CK[PostgresSaver]
  CK --> DB[(Puntos de control persistentes)]
  ING[ingest.py] --> V
  LLM[OpenAI: chat y embeddings] --> AG
```

## Base de conocimiento y fragmentación

La base inicial es `knowledge_base/guia_videojuegos.md`, una guía propia en español sobre géneros, plataformas, accesibilidad, recomendaciones y seguridad. Puedes añadir archivos `.md` o `.txt` en esa carpeta.

`ingest.py` divide el contenido en fragmentos de **800 caracteres**, con **120 caracteres de solapamiento**. Los separadores priorizan títulos, párrafos y frases para mantener juntas ideas relacionadas. El solapamiento conserva contexto cuando una explicación cruza el límite entre fragmentos. Cada fragmento se convierte en un vector de 1536 dimensiones con `text-embedding-3-small` y se guarda en pgvector con su fuente. La búsqueda usa distancia coseno.

## Herramientas del agente

- **Consulta de la guía:** la herramienta RAG busca pasajes pertinentes y devuelve texto y fuente. Las respuestas deben citar los pasajes recuperados.
- **Consulta externa:** la API de Wikipedia permite obtener información general cuando la pregunta requiere una búsqueda fuera de la guía. El agente decide cuándo llamarla.

El agente evita afirmar que la guía cubre información que no contiene. La información de juegos puede cambiar; verifica fechas, disponibilidad y clasificación por edad en fuentes oficiales.

## Sesiones y usuarios

Supabase Auth gestiona el registro e inicio de sesión. Las conversaciones guardan el identificador del propietario y las consultas filtran por el UUID autenticado. Cada conversación tiene un `thread_id` estable para que `PostgresSaver` restaure su historial. La interfaz permite crear conversaciones y volver a las anteriores.

## Variables de entorno

Crea un archivo `.env` local a partir de `.env.example`, o define estas variables en el panel privado del servicio de despliegue. **Nunca publiques sus valores ni los incluyas en Git.**

| Variable | Uso |
| --- | --- |
| `OPENAI_API_KEY` | Clave del servicio de modelos OpenAI |
| `OPENAI_CHAT_MODEL` | Modelo conversacional; valor sugerido: `gpt-4o-mini` |
| `OPENAI_EMBEDDING_MODEL` | Modelo de vectores; valor sugerido: `text-embedding-3-small` |
| `SUPABASE_URL` | URL del proyecto Supabase |
| `SUPABASE_ANON_KEY` | Clave pública del proyecto, usada por el servidor para Auth |
| `DATABASE_URL` | Conexión PostgreSQL con SSL y acceso a pgvector |

## Ejecución local

1. Crea un proyecto Supabase con autenticación por correo y PostgreSQL.
2. Habilita la extensión `vector` y ejecuta `schema.sql` con un rol administrador.
3. Usa una conexión PostgreSQL directa o de sesión, compatible con conexiones persistentes, y exige SSL.
4. Instala Python 3.12 o superior y las dependencias:

   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\Activate.ps1
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ```

5. Completa las variables en `.env`.
6. Indexa la guía: `python ingest.py`.
7. Inicia la interfaz: `streamlit run app.py`.

## Despliegue en Railway

1. Crea el servicio desde este repositorio y la rama `main`; Railway detecta el `Dockerfile`.
2. Añade las variables de entorno en el panel privado del servicio.
3. Publica el servicio y genera su dominio HTTPS.
4. Configura el dominio como URL del sitio y URL de redirección permitida en Supabase Auth.
5. Ejecuta `python ingest.py` en un entorno con acceso a OpenAI y Supabase para cargar la guía inicial.
6. Crea dos cuentas de prueba y comprueba que cada una solo vea sus propias conversaciones.

## Privacidad y límites

Las claves se mantienen en el servidor. La aplicación verifica la sesión con Supabase y filtra las conversaciones por usuario. Las páginas consultadas por Wikipedia se tratan como contenido externo no confiable. Las respuestas pueden contener errores; revisa la información importante con las fuentes oficiales. El costo y la latencia dependen del modelo, del uso de herramientas y del tamaño del historial.

## Entrega

- **Aplicación en producción:** pendiente de configurar credenciales y publicar el servicio.
- **Repositorio público:** https://github.com/Pabriel15/ludoteca-ia
- **Usuario de prueba:** pendiente de crear en Supabase; comparte las credenciales con el docente por un canal privado, nunca en este repositorio.
- **Video (máximo 3 minutos):** pendiente; debe mostrar RAG, Wikipedia, historial y aislamiento entre dos cuentas.
- **Informe PDF:** incluye arquitectura, instalación, despliegue, límites y conclusiones. Añade capturas reales y la URL pública después de las pruebas en producción.
