# Ludoteca IA

Agente web en español especializado en videojuegos. Usa LangChain `create_agent`, una
base de conocimiento propia con RAG en Supabase pgvector, una herramienta de búsqueda
externa, autenticación de usuarios y memoria de conversación persistente.

**Proveedor de chat:** Cerebras. **Embeddings:** FastEmbed multilingüe ejecutado localmente;
no se requiere una clave de OpenAI ni se envían documentos a un servicio de embeddings.

## Arquitectura

```mermaid
flowchart LR
  U[Usuario] --> UI[Interfaz Streamlit]
  UI --> AUTH[Autenticación Supabase]
  UI --> META[Conversaciones filtradas por usuario]
  UI --> DOCS[Documentos privados por usuario]
  UI --> AG[Agente LangChain create_agent]
  AG --> RAG[Herramienta RAG]
  RAG --> V[(Supabase Postgres con pgvector)]
  DOCS --> V
  AG --> W[API de Wikipedia]
  AG --> CB[Chat Cerebras]
  AG --> CK[PostgresSaver]
  CK --> DB[(Puntos de control persistentes)]
  ING[ingest.py] --> V
  ING --> FE[FastEmbed local]
```

## Base de conocimiento y fragmentación

La guía inicial en español está en `knowledge_base/guia_videojuegos.md`. Puedes añadir
archivos `.md` o `.txt` a esa carpeta.

`ingest.py` divide el texto con `RecursiveCharacterTextSplitter`: **800 caracteres por
fragmento y 120 de solapamiento**. El tamaño mantiene juntas explicaciones breves sobre
un tema; el solapamiento conserva contexto cuando una frase queda cerca del corte. Los
separadores priorizan títulos y párrafos.

FastEmbed ejecuta localmente `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`,
un modelo multilingüe de 384 dimensiones. pgvector guarda los vectores y busca con distancia
coseno. La primera ejecución descarga el modelo en el entorno donde corre la aplicación;
no se necesita un token de embeddings. Al añadir o cambiar documentos, vuelve a ejecutar
`python ingest.py`.

### Documentos personales

En la sección **Mis documentos**, cada cuenta puede subir PDF con texto seleccionable, TXT o
Markdown. La app guarda el original y sus fragmentos en PostgreSQL, muestra una vista previa
del texto extraído y permite descargar el original. Después se pueden consultar desde **Chat**;
la herramienta `buscar_documentos_subidos` recupera hasta cuatro pasajes y cita el archivo,
la página (en PDF) y el fragmento. Las consultas, vistas previas y descargas siempre filtran
por el UUID de la cuenta autenticada.

Límites: 10 archivos por cuenta, 5 MB por archivo, hasta 250 páginas PDF y 500 000 caracteres
extraídos. Se aceptan cargas de hasta 20 MB por lote. No se indexan PDF escaneados sin texto
seleccionable. Los fragmentos usan el mismo modelo de embeddings y chunking descritos arriba.
Las tablas privadas son `user_documents` y `user_document_chunks`, con RLS habilitado y acceso
revocado para los roles públicos `anon` y `authenticated`.

## Herramientas del agente

- **Consulta de la guía:** la herramienta RAG busca hasta cuatro pasajes y entrega el nombre
  del archivo y el fragmento para que la respuesta pueda citarlos.
- **Consulta externa:** la API de Wikipedia en español aporta contexto cuando la pregunta
  requiere información fuera de la guía. El agente decide cuándo usarla y devuelve el enlace.
- **Modelo conversacional:** `ChatCerebras` usa el modelo `qwen-3.8-27b`, que admite llamadas
  a herramientas en la API compartida de Cerebras.

El agente distingue los datos encontrados de sus inferencias. Los resultados externos se
tratan como contenido no confiable. Confirma en fuentes oficiales los datos que pueden
cambiar, como precios, disponibilidad y clasificación por edad.

## Sesiones y usuarios

Supabase Auth gestiona el registro y el inicio de sesión por correo. Cada conversación guarda
el UUID de su propietario, y las consultas solo muestran conversaciones de la cuenta activa.
`PostgresSaver` conserva el historial con un `thread_id` estable por usuario y conversación.
La interfaz permite iniciar una conversación, ver las anteriores y continuar una sesión.

## Variables de entorno

Copia `.env.example` a `.env` en local o añade estas variables en la configuración privada
de Railway. **No publiques sus valores ni los incluyas en Git.**

| Variable | Uso |
| --- | --- |
| `CEREBRAS_API_KEY` | Clave de la API de Cerebras para el modelo de chat |
| `CEREBRAS_CHAT_MODEL` | Modelo de chat; valor sugerido: `qwen-3.8-27b` |
| `EMBEDDING_MODEL` | Modelo FastEmbed local; valor sugerido: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| `SUPABASE_URL` | URL del proyecto Supabase |
| `SUPABASE_ANON_KEY` | Clave pública del proyecto para Supabase Auth, usada en el servidor |
| `DATABASE_URL` | Conexión PostgreSQL de servidor con SSL y pgvector |

## Ejecución local

1. Crea un proyecto Supabase con autenticación por correo y PostgreSQL.
2. Habilita la extensión `vector` y ejecuta `schema.sql` con un rol administrador.
3. Usa una conexión PostgreSQL directa o de sesión que permita conexiones persistentes y exige SSL.
4. Instala Python 3.12 o superior y las dependencias:

   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\Activate.ps1
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   ```

5. Completa las variables en `.env`. La clave requerida para generar respuestas es `CEREBRAS_API_KEY`.
6. Indexa la guía: `python ingest.py`.
7. Inicia la interfaz: `streamlit run app.py`.

## Despliegue en Railway

1. Crea el servicio desde este repositorio y la rama `main`; Railway detecta el `Dockerfile`.
2. Añade las variables de entorno en el panel privado del servicio.
3. Genera un dominio HTTPS desde la configuración de red.
4. Configura ese dominio como URL del sitio y URL de redirección permitida en Supabase Auth.
5. Ejecuta `python ingest.py` en un entorno con acceso a la base de datos para cargar la guía.
6. Prueba la recuperación RAG, Wikipedia, la reanudación del historial y el aislamiento entre dos usuarios.

## Privacidad y límites

La clave de Cerebras y las claves de Supabase permanecen en el servidor. El texto de preguntas
y los pasajes recuperados se envían a Cerebras para generar respuestas; FastEmbed genera los
vectores localmente. Los archivos originales y el texto extraído se conservan en PostgreSQL.
No subas documentos sensibles o que no tengas permiso de almacenar. La app valida la sesión
con Supabase y filtra las conversaciones y documentos por usuario. Wikipedia se trata como
fuente externa no confiable. Las respuestas pueden contener errores. El uso de Cerebras puede
estar sujeto a cuotas y límites de velocidad de la cuenta.

## Pruebas realizadas en producción

El 12 de diciembre de 2026 se verificaron estas funciones en la aplicación publicada:

- **RAG:** la pregunta sobre la diferencia entre género y mecánica recibió una respuesta con citas a guia_videojuegos.md.
- **Herramienta externa:** la pregunta sobre quién desarrolló Hollow Knight devolvió enlaces de Wikipedia al juego y a Team Cherry.
- **Historial:** al cambiar a otra conversación y volver, reaparecieron las preguntas y respuestas anteriores.
- **Aislamiento de usuarios:** la cuenta A tenía conversaciones; la cuenta B inició con la lista vacía. Al crear una conversación para B, su lista mostró solo esa sesión.

No se guardan correos ni contraseñas en este repositorio. Aún faltan las capturas de pantalla y publicar el video de demostración.

## Entrega

- **Aplicación pública:** https://ludoteca-ia-production.up.railway.app/ (interfaz en español; guía indexada en 7 fragmentos).
- **Repositorio público:** https://github.com/Pabriel15/ludoteca-ia
- **Usuario de prueba:** dos cuentas distintas ya verificadas; comparte una credencial de evaluación con el docente por un canal privado, nunca en este repositorio.
- **Video de hasta 3 minutos:** pendiente; el guion está preparado localmente. Debe mostrar RAG, Wikipedia, historial y aislamiento entre dos cuentas.
- **Informe PDF:** incluye los resultados comprobados; falta incorporar las capturas reales.
