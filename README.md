# Ludoteca IA

Agente web en español especializado en videojuegos. Combina LangChain `create_agent`,
RAG sobre Supabase Postgres/pgvector, una herramienta de consulta externa a Wikipedia,
autenticación de Supabase y conversaciones persistentes con `PostgresSaver`.

## Arquitectura

```mermaid
flowchart LR
  U[Usuario] --> UI[Streamlit]
  UI --> AUTH[Autenticación Supabase]
  UI --> APP[Agente LangChain create_agent]
  APP --> RAG[Herramienta RAG]
  RAG --> V[(Supabase Postgres + pgvector)]
  APP --> W[Wikipedia API]
  APP --> CK[PostgresSaver]
  CK --> DB[(Puntos de control en Postgres)]
  UI --> META[Conversaciones con owner_id]
  META --> DB
  ING[ingest.py] --> V
  LLM[Modelo y vectores de OpenAI] --> APP
```

## Base de conocimiento y fragmentación

El material inicial está en `knowledge_base/guia_videojuegos.md`; puedes agregar archivos
`.md` o `.txt` en esa carpeta. `ingest.py` usa `RecursiveCharacterTextSplitter` con
800 caracteres por fragmento y 120 caracteres de solapamiento. Este tamaño mantiene juntas
explicaciones breves sobre una idea; el solapamiento conserva términos que cruzan los límites.
Los separadores priorizan títulos y párrafos. `text-embedding-3-small` genera vectores
de 1536 dimensiones y pgvector los consulta por distancia coseno. Ejecuta la indexación al
añadir o reemplazar documentos.

## Variables de entorno

Duplica `.env.example` como `.env` para local o carga los nombres en la configuración segura
del proveedor. Nunca subas valores secretos al repositorio.

| Variable | Uso |
| --- | --- |
| `OPENAI_API_KEY` | Acceso al modelo de OpenAI |
| `OPENAI_CHAT_MODEL` | Modelo conversacional; por defecto `gpt-4o-mini` |
| `OPENAI_EMBEDDING_MODEL` | Modelo para generar vectores; por defecto `text-embedding-3-small` |
| `SUPABASE_URL` | URL del proyecto Supabase |
| `SUPABASE_ANON_KEY` | Clave pública para Supabase Auth; se usa solo en servidor |
| `DATABASE_URL` | Conexión Postgres de servidor con extensión `vector` |

## Ejecución local

1. Crea un proyecto Supabase con autenticación por correo habilitada y PostgreSQL.
2. Habilita pgvector y ejecuta `schema.sql` como administrador de base de datos. La app
   también asegura la creación de sus tablas al arrancar.
3. Usa una conexión Postgres directa o de sesión, apta para conexiones persistentes. En
   Supabase, configura SSL requerido.
4. Instala Python 3.12 o superior, crea un entorno virtual y ejecuta `pip install -r requirements.txt`.
5. Copia `.env.example` a `.env` y completa allí las variables. La app carga ese archivo al iniciar; no lo subas a GitHub.
6. Ejecuta `streamlit run app.py`.
7. En otra terminal, ejecuta `python ingest.py` para cargar la guía a pgvector.

## Despliegue en Railway

1. Sube este repositorio a GitHub y crea un servicio Railway desde el repositorio.
2. Railway detecta el `Dockerfile`. Añade las variables indicadas en la tabla al entorno del servicio.
3. Genera un dominio público desde la configuración de red de Railway.
4. En la autenticación de Supabase, configura el dominio como URL del sitio y URL permitida.
5. Ejecuta `python ingest.py` desde el entorno con acceso a la base de datos para indexar la guía.
6. Crea dos usuarios desde la interfaz y verifica que cada cuenta vea únicamente sus conversaciones.

## Privacidad y límites

Las credenciales y las llamadas al modelo permanecen del lado del servidor. Supabase Auth
verifica el token; las consultas de conversación filtran por el UUID del usuario, y el
mecanismo de memoria persistente usa un `thread_id` compuesto por usuario y conversación.
No compartas datos personales en preguntas. Los resultados web se tratan como contenido no confiable. Las
respuestas del modelo pueden contener errores; revisa fechas y clasificaciones con fuentes
oficiales. Latencia y costo dependen del modelo, el número de llamadas a herramientas y el
tamaño del historial.

## Pendientes de publicación para la entrega

- URL de producción: completar después del despliegue.
- Repositorio: completar al publicar el proyecto en GitHub.
- Usuario de prueba: crear en Supabase; compartir por un canal privado con el docente.
- Video de hasta 3 minutos: grabar RAG, búsqueda externa, historial y aislamiento entre dos cuentas.
- Evidencias: incorporar capturas reales de cada prueba en el informe PDF.
