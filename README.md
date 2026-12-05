# 🔎 Metabuscador Multimedia Pro
2
 
3
<div align="center">
4
 
5
![Version](https://img.shields.io/badge/versi%C3%B3n-v7.0-blue)
6
![Python](https://img.shields.io/badge/Python-3.10%2B-green)
7
![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-red)
8
![License](https://img.shields.io/badge/Licencia-MIT-yellow)
9
 
10
**Metabuscador que agrega más de 20 fuentes de imágenes, videos y audio libres en una sola consulta.**
11
 
12
[Características](#-características) · [Arquitectura](#-arquitectura) · [Instalación](#-instalación) · [Uso](#-uso) · [API](#-documentación-de-la-api) · [Licencias](#-licencias-del-contenido)
13
 
14
</div>
15
 
16
---
17
 
18
## 📖 Descripción
19
 
20
**Metabuscador Multimedia Pro** es una aplicación web full-stack que realiza búsquedas paralelas en múltiples APIs de contenido multimedia abierto y gratuito, unifica los resultados en una sola interfaz, los ordena por relevancia y permite previsualizarlos y descargarlos directamente.
21
 
22
Está diseñado para creadores de contenido, diseñadores, educadores y desarrolladores que necesitan encontrar material multimedia libre de forma rápida, sin visitar cada plataforma por separado.
23
 
24
### ¿Por qué un metabuscador?
25
 
26
- ⚡ **Una consulta, veinte fuentes**: no vuelvas a buscar manualmente en Unsplash, Pixabay, Openverse, NASA o YouTube.
27
- 🎯 **Relevancia inteligente**: los resultados se puntúan según la coincidencia de términos, resolución y popularidad.
28
- 📥 **Descarga directa**: proxy de descarga integrado que resuelve cabeceras CORS y referers de cada fuente.
29
- 🔓 **Contenido legal**: prioriza licencias abiertas (CC, dominio público, licencias tipo Pexels/Unsplash) aptas para uso comercial.
30
 
31
---
32
 
33
## ✨ Características
34
 
35
| Categoría | Detalle |
36
|---|---|
37
| 🔍 **Búsqueda federada** | Consultas paralelas (`asyncio` + `httpx`) a todas las fuentes con timeout controlado |
38
| 🧠 **Ranking por relevancia** | Puntuación propia: coincidencia de términos en título/descripción + resolución + popularidad |
39
| 🗄️ **Cache en memoria** | TTL de 10 minutos por consulta — respuestas instantáneas en búsquedas repetidas |
40
| 📥 **Proxy de descarga** | Endpoint dedicado que resuelve referer/CORS por sitio y fuerza `Content-Disposition: attachment` |
41
| 🎛️ **Filtros** | Por tipo de medio (imagen/video/audio) y por calidad (HD ≥ 1200px de ancho) |
42
| 🌗 **UI responsiva** | Grid adaptable, modo claro/oscuro, lazy-loading de miniaturas |
43
| 🛡️ **Degradación elegante** | Si una fuente falla, se omiten sus resultados; la búsqueda nunca falla completa |
44
 
45
### Fuentes integradas
46
 
47
| Fuente | Tipo | Requiere clave | Cobertura |
48
|---|---|---|---|
49
| **SearXNG** (Google, Bing, DuckDuckGo, Qwant) | Imágenes | ❌ (self-hosted) | General |
50
| **SearXNG** (YouTube, Vimeo) | Videos | ❌ (self-hosted) | General |
51
| **Unsplash** | Imágenes | ✅ gratis | Fotografía profesional |
52
| **Pixabay** | Imágenes | ✅ gratis | Mixto |
53
| **Pixabay Video** | Videos | ✅ gratis | Stock HD/4K |
54
| **Coverr** | Videos 4K | ✅ gratis | Stock cinematográfico |
55
| **Openverse** | Imágenes | ❌ | CC / dominio público |
56
| **Openverse Audio** | Audio | ❌ | Música y efectos CC |
57
| **Pexels** | Imágenes + videos | ✅ (registro pausado) | Reservado para futuro |
58
| **NASA Image Library** | Imágenes / video | ❌ | Espacio y aeronáutica |
59
| **Met Museum** | Imágenes | ❌ | Arte clásico (492k obras) |
60
| **Art Institute of Chicago** | Imágenes | ❌ | Arte moderno y clásico |
61
| **iNaturalist** | Imágenes | ❌ | Biodiversidad y naturaleza |
62
| **Wikimedia Commons** | Imágenes | ❌ | Enciclopédico |
63
| **Library of Congress** | Imágenes | ❌ | Archivo histórico |
64
 
65
> **Nota sobre Pexels**: el proyecto mantiene el soporte completo de Pexels (fotos y videos). Su programa de registro de claves API está temporalmente pausado; al reactivarse, basta con añadir la clave al `.env` para que la fuente se active automáticamente.
66
 
67
---
68
 
69
## 🏗️ Arquitectura
70
 

      
┌─────────────────────┐ ┌─────────────────────────────┐
│ frontend/index.html │ HTTP │ backend/main.py │
│ (JS + CSS básico) │ ──────► │ (FastAPI) │
└─────────────────────┘ └──────────┬──────────────────┘
│ asyncio.gather()
┌──────────────────┼─────────────────────┐
▼ ▼ ▼
┌────────────────┐ ┌────────────────┐ ┌────────────────┐
│ API con clave │ │ APIs libres │ │ SearXNG │
│ Unsplash │ │ Openverse │ │ (Docker:8080) │
│ Pixabay │ │ NASA · Met │ │ ├ Google │
│ Coverr │ │ ArtIC · iNat │ │ ├ Bing │
│ (Pexels*) │ │ Wikimedia · LOC│ │ ├ YouTube │
└────────────────┘ └────────────────┘ │ └ Vimeo … │
└────────────────┘

Texto


        
 
**Flujo de una búsqueda:**
 
1. El frontend envía `GET /api/search?q=…` al backend FastAPI.
2. El backend verifica el cache (TTL 10 min). Si existe, responde al instante.
3. Lanza todas las consultas **en paralelo** con `asyncio.gather()`, cada una con su parser dedicado y timeout de 25 s.
4. Normaliza los resultados a un esquema común (`title`, `image`, `url`, `source`, `type`, `download`, `width`, `height`).
5. Deduplica por URL, descarta resultados sin miniatura y ordena por **puntuación de relevancia**.
6. Devuelve JSON unificado; el frontend renderiza la grilla de tarjetas.
 
**Stack tecnológico:**
 
- **Backend**: Python 3.10+, FastAPI, httpx (async), Uvicorn, python-dotenv
- **Metabúsqueda**: SearXNG (Docker, salida JSON habilitada)
- **Frontend**: HTML5 + CSS + JavaScript vanilla (sin dependencias)
- **Infraestructura**: Docker Compose para SearXNG
 
---
 
## 🚀 Instalación
 
### Requisitos previos
 
- **Python 3.10 o superior** — [python.org](https://www.python.org/downloads/)
- **Docker Desktop** (opcional, para SearXNG) — [docker.com](https://www.docker.com/products/docker-desktop/)
- **Git**
 
### 1. Clonar el repositorio
 
```bash
git clone https://github.com/diegosancriss16-tech/metabuscador.git
cd metabuscador

      
2. Crear un entorno virtual e instalar dependencias
bash


        
1
# Windows (PowerShell)
2
python -m venv .venv
3
.venv\Scripts\Activate.ps1
4
pip install -r requirements.txt
5
 
6
# Linux / macOS
7
python3 -m venv .venv
8
source .venv/bin/activate
9
pip install -r requirements.txt

      
3. Configurar las claves de API
Copia la plantilla y rellena tus claves:

bash


        
1
cp .env.example .env   # Windows: copy .env.example .env

      
Contenido del .env:

ini


        
1
# ── Claves gratuitas (ver sección de registro más abajo) ──
2
UNSPLASH_KEY=tu_clave_de_acceso_unsplash
3
PIXABAY_KEY=tu_clave_pixabay
4
COVERR_KEY=tu_clave_coverr
5
PEXELS_KEY=            # opcional — registro pausado temporalmente
6
 
7
# ── Metabúsqueda local ──
8
SEARXNG_URL=http://localhost:8080

      
⚠️ Seguridad : el archivo .envestá excluido del repositorio vía .gitignore. Nunca subas claves reales a GitHub. Si expone una clave accidental, regénérala de inmediato en el panel de cada servicio.

¿Cómo obtener las claves? (todas son gratuitas)
Servicio	Registro	Notas
Unsplash	unsplash.com/developers → Nueva aplicación	Usa la Clave de Acceso . Demostración límite: 50 búsquedas/hora
Pixabay	pixabay.com/api/docs	Clave automática al registrarse
Coverr	api.coverr.co	1.000 llamadas/mes gratis. Requiere atribución en la UI
Péxeles	pexels.com/api	Registro pausado — la fuente se activa sola si añades clave

Todas las fuentes sin clave (Openverse, NASA, Met, ArtIC, iNaturalist, Wikimedia, LOC, SearXNG) funcionan desde el primer arranque.

4. (Opcional) Levantar SearXNG con Docker
SearXNG multiplica la cobertura agregando Google Imágenes, Bing, DuckDuckGo, YouTube y Vimeo como fuentes agregadas.

bash


        
1
docker compose up -d

      
Verifica en http://localhost:8080— debes cargar la interfaz de SearXNG.

Si no usas Docker, la aplicación funciona igualmente con el resto de fuentes (SearXNG simplemente omite).

5. Iniciar el backend
bash


        
1
uvicorn backend.main:app --reload

      
El servidor arranca en http://127.0.0.1:8000.

6. Abrir el frontend
Abra frontend/index.htmldirectamente en su navegador, o visite la documentación interactiva de la API en:

Swagger UI:http://127.0.0.1:8000/docs
ReDoc:http://127.0.0.1:8000/redoc
💻 Uso
Búsqueda básica
Escribe tu consulta (mejores resultados con 2-3 términos : bosque niebla, gato negro).
Opcionalmente filtra por tipo de medio (Imágenes / Vídeos / Audio) y calidad (HD).
Pulsa Buscar . Las tarjetas muestran la fuente de origen en cada resultado.
Usa ⬇ para descargar o Ver ↗ para abrir el original en la fuente.
Comprobación de salud
bash


        
1
curl http://127.0.0.1:8000/api/health

      
json


        
1
{
2
  "status": "ok",
3
  "cache_size": 3,
4
  "unsplash": true,
5
  "pixabay": true,
6
  "coverr": true,
7
  "searxng": true,
8
  "pexels": false
9
}

      
📚 Documentación de la API
GET /api/search
Parámetros de consulta:

Parámetro	Tipo	Requerido	Descripción
q	cadena	✅	Términos de búsqueda
media_type	cadena	❌	image| video|audio
quality	cadena	❌	high= filtra a ≥1200px y ordena por resolución
page	int	❌	Página de resultados (predeterminado: 1)
per_page	int	❌	Resultados por fuente (1–50, predeterminado: 20)

Esquema de resultado:

json


        
1
{
2
  "query": "montaña niebla",
3
  "page": 1,
4
  "count": 87,
5
  "results": [
6
    {
7
      "title": "Montañas en la niebla al amanecer",
8
      "image": "https://…/thumbnail.jpg",
9
      "url": "https://unsplash.com/photos/abc",
10
      "source": "Unsplash",
11
      "type": "image",
12
      "download": "https://…/original.jpg",
13
      "extra": "John Doe - 342 likes",
14
      "width": 4032,
15
      "height": 3024
16
    }
17
  ]
18
}

      
GET /api/download?url=…
Proxy de descarga. Resuelve cabeceras Refererpor sitio, sigue redirecciones y devuelve el archivo con Content-Disposition: attachment.

GET /api/health
Estado del servicio y de cada fuente configurada.

📁 Estructura del proyecto
Texto


        
metabuscador/
├── backend/
│   └── main.py            # API FastAPI: fuentes, parsers, cache, proxy
├── frontend/
│   └── index.html         # Interfaz (single-file: HTML + CSS + JS)
├── searxng/
│   └── settings.yml       # Config de SearXNG (JSON + motores habilitados)
├── docker-compose.yml     # Servicio SearXNG
├── .env.example           # Plantilla de configuración
├── requirements.txt       # Dependencias Python
├── iniciar.bat            # Arranque rápido en Windows
└── README.md

      
⚖️ Licencias del contenido
El software se distribuye bajo licencia MIT. El contenido mostrado pertenece a cada fuente y mantiene su licencia original:

Fuente	Licencia del contenido
Openverse, Wikimedia, Met, ArtIC, LOC	Creative Commons / Dominio público
Unsplash	Licencia Unsplash (uso comercial sin atribución)
Pixabay	Licencia de contenido
Coverr	Uso comercial gratuito, atribución recomendada
SearXNG (Google/Bing/YouTube)	⚠️ Respeta los derechos de cada autor — los resultados apuntan a la fuente original

🗺️ Hoja de ruta
[ ] Traducción automática de consultas al inglés para ampliar cobertura
[ ] Filtro “solo licencia comercial” en la UI
[ ] Persistencia del caché en Redis
[ ] Historial de búsquedas y colecciones/favoritos
[ ] Despliegue en producción (Dockerfile único + Nginx)
🤝 Contribuciones
Las contribuciones son bienvenidas. Para agregar una nueva fuente multimedia:

Crea un analizador dedicado ( p_nuevafuente) que normaliza el esquema común de resultados.
Agregue la llamada en el bloque tasksdel endpoint /api/search(con clave opcional vía .env).
Incluye la fuente en la tabla de fuentes y en /api/health.
📄 Licencia
MIT © diegosancris16-tech

Texto


        
 
---
 
## 📌 Detalles finales
 
1. **Revisa la URL del repo** — puse `diegosancriss16-tech/metabuscador` según tu captura; verifica que coincida con tu usuario exacto.
2. **Publica**:
   ```powershell
   git add .
   git commit -m "README profesional: arquitectura, instalación, API y licencias"
   git push
