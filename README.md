# 🔎 Metabuscador Multimedia Pro

<div align="center">

![Version](https://img.shields.io/badge/versi%C3%B3n-v7.0-blue)
![Python](https://img.shields.io/badge/Python-3.10%2B-green)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-red)
![License](https://img.shields.io/badge/Licencia-MIT-yellow)

**Metabuscador que agrega más de 20 fuentes de imágenes, videos y audio libres en una sola consulta.**

[Características](#-características) · [Arquitectura](#-arquitectura) · [Instalación](#-instalación) · [Uso](#-uso) · [API](#-documentación-de-la-api) · [Licencias](#-licencias-del-contenido)

</div>

---

## 📖 Descripción

**Metabuscador Multimedia Pro** es una aplicación web full-stack que realiza búsquedas paralelas en múltiples APIs de contenido multimedia abierto y gratuito, unifica los resultados en una sola interfaz, los ordena por relevancia y permite previsualizarlos y descargarlos directamente.

Está diseñado para creadores de contenido, diseñadores, educadores y desarrolladores que necesitan encontrar material multimedia libre de forma rápida, sin visitar cada plataforma por separado.

### ¿Por qué un metabuscador?

- ⚡ **Una consulta, veinte fuentes**: no vuelvas a buscar manualmente en Unsplash, Pixabay, Openverse, NASA o YouTube.
- 🎯 **Relevancia inteligente**: los resultados se puntúan según la coincidencia de términos, resolución y popularidad.
- 📥 **Descarga directa**: proxy de descarga integrado que resuelve cabeceras CORS y referers de cada fuente.
- 🔓 **Contenido legal**: prioriza licencias abiertas (CC, dominio público, licencias tipo Pexels/Unsplash) aptas para uso comercial.

---

## ✨ Características

| Categoría | Detalle |
|---|---|
| 🔍 **Búsqueda federada** | Consultas paralelas (`asyncio` + `httpx`) a todas las fuentes con timeout controlado |
| 🧠 **Ranking por relevancia** | Puntuación propia: coincidencia de términos en título/descripción + resolución + popularidad |
| 🗄️ **Cache en memoria** | TTL de 10 minutos por consulta — respuestas instantáneas en búsquedas repetidas |
| 📥 **Proxy de descarga** | Endpoint dedicado que resuelve referer/CORS por sitio y fuerza `Content-Disposition: attachment` |
| 🎛️ **Filtros** | Por tipo de medio (imagen/video/audio) y por calidad (HD ≥ 1200px de ancho) |
| 🌗 **UI responsiva** | Grid adaptable, modo claro/oscuro, lazy-loading de miniaturas |
| 🛡️ **Degradación elegante** | Si una fuente falla, se omiten sus resultados; la búsqueda nunca falla completa |

### Fuentes integradas

| Fuente | Tipo | Requiere clave | Cobertura |
|---|---|---|---|
| **SearXNG** (Google, Bing, DuckDuckGo, Qwant) | Imágenes | ❌ (self-hosted) | General |
| **SearXNG** (YouTube, Vimeo) | Videos | ❌ (self-hosted) | General |
| **Unsplash** | Imágenes | ✅ gratis | Fotografía profesional |
| **Pixabay** | Imágenes | ✅ gratis | Mixto |
| **Pixabay Video** | Videos | ✅ gratis | Stock HD/4K |
| **Coverr** | Videos 4K | ✅ gratis | Stock cinematográfico |
| **Openverse** | Imágenes | ❌ | CC / dominio público |
| **Openverse Audio** | Audio | ❌ | Música y efectos CC |
| **Pexels** | Imágenes + videos | ✅ (registro pausado) | Reservado para futuro |
| **NASA Image Library** | Imágenes / video | ❌ | Espacio y aeronáutica |
| **Met Museum** | Imágenes | ❌ | Arte clásico (492k obras) |
| **Art Institute of Chicago** | Imágenes | ❌ | Arte moderno y clásico |
| **iNaturalist** | Imágenes | ❌ | Biodiversidad y naturaleza |
| **Wikimedia Commons** | Imágenes | ❌ | Enciclopédico |
| **Library of Congress** | Imágenes | ❌ | Archivo histórico |

> **Nota sobre Pexels**: el proyecto mantiene el soporte completo de Pexels (fotos y videos). Su programa de registro de claves API está temporalmente pausado; al reactivarse, basta con añadir la clave al `.env` para que la fuente se active automáticamente.

---

## 🏗️ Arquitectura

```
┌─────────────────────┐         ┌──────────────────────────────┐
│  frontend/index.html │  HTTP   │       backend/main.py        │
│  (vanilla JS + CSS)  │ ──────► │        (FastAPI)             │
└─────────────────────┘         └──────────┬───────────────────┘
                                           │  asyncio.gather()
                        ┌──────────────────┼──────────────────────┐
                        ▼                  ▼                      ▼
              ┌────────────────┐  ┌────────────────┐    ┌────────────────┐
              │  APIs con clave │  │  APIs libres    │    │    SearXNG     │
              │  Unsplash       │  │  Openverse      │    │  (Docker:8080) │
              │  Pixabay        │  │  NASA · Met     │    │  ├ Google      │
              │  Coverr         │  │  ArtIC · iNat   │    │  ├ Bing        │
              │  (Pexels*)      │  │  Wikimedia · LOC│    │  ├ YouTube     │
              └────────────────┘  └────────────────┘    │  └ Vimeo …     │
                                                        └────────────────┘
```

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
```

### 2. Crear entorno virtual e instalar dependencias

```bash
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configurar las claves de API

Copia la plantilla y rellena tus claves:

```bash
cp .env.example .env   # Windows: copy .env.example .env
```

Contenido del `.env`:

```ini
# ── Claves gratuitas (ver tabla de registro más abajo) ──
UNSPLASH_KEY=tu_clave_de_acceso_unsplash
PIXABAY_KEY=tu_clave_pixabay
COVERR_KEY=tu_clave_coverr
PEXELS_KEY=            # opcional — registro pausado temporalmente

# ── Metabúsqueda local ──
SEARXNG_URL=http://localhost:8080
```

> ⚠️ **Seguridad**: el archivo `.env` está excluido del repositorio vía `.gitignore`. Nunca subas claves reales a GitHub. Si expones una clave accidentalmente, regénérala de inmediato en el panel de cada servicio.

#### ¿Cómo obtener las claves? (todas son gratuitas)

| Servicio | Registro | Notas |
|---|---|---|
| **Unsplash** | [unsplash.com/developers](https://unsplash.com/developers) → New Application | Usa la **Access Key**. Límite demo: 50 búsquedas/hora |
| **Pixabay** | [pixabay.com/api/docs](https://pixabay.com/api/docs/) | Clave automática al registrarse |
| **Coverr** | [api.coverr.co](https://api.coverr.co/) | 1.000 llamadas/mes gratis. Requiere atribución en la UI |
| **Pexels** | [pexels.com/api](https://www.pexels.com/api/) | Registro pausado — la fuente se activa sola si añades clave |

Todas las fuentes **sin clave** (Openverse, NASA, Met, ArtIC, iNaturalist, Wikimedia, LOC, SearXNG) funcionan desde el primer arranque.

### 4. (Opcional) Levantar SearXNG con Docker

SearXNG multiplica la cobertura añadiendo Google Imágenes, Bing, DuckDuckGo, YouTube y Vimeo como fuentes agregadas.

```bash
docker compose up -d
```

Verifica en `http://localhost:8080` — debe cargarse la interfaz de SearXNG.

> Si no usas Docker, la aplicación funciona igualmente con el resto de fuentes (SearXNG simplemente se omite).

### 5. Iniciar el backend

```bash
uvicorn backend.main:app --reload
```

El servidor arranca en `http://127.0.0.1:8000`.

### 6. Abrir el frontend

Abre `frontend/index.html` directamente en tu navegador, o visita la documentación interactiva de la API en:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

---

## 💻 Uso

### Búsqueda básica

1. Escribe tu consulta (mejores resultados con **2-3 términos**: `bosque niebla`, `gato negro`).
2. Opcionalmente filtra por **tipo de medio** (Imágenes / Videos / Audio) y **calidad** (HD).
3. Pulsa **Buscar**. Las tarjetas muestran la fuente de origen en cada resultado.
4. Usa **⬇** para descargar o **Ver ↗** para abrir el original en la fuente.

### Health check

```bash
curl http://127.0.0.1:8000/api/health
```

```json
{
  "status": "ok",
  "cache_size": 3,
  "unsplash": true,
  "pixabay": true,
  "coverr": true,
  "searxng": true,
  "pexels": false
}
```

---

## 📚 Documentación de la API

### `GET /api/search`

| Parámetro | Tipo | Requerido | Descripción |
|---|---|---|---|
| `q` | string | ✅ | Términos de búsqueda |
| `media_type` | string | ❌ | `image` \| `video` \| `audio` |
| `quality` | string | ❌ | `high` = filtra a ≥1200px y ordena por resolución |
| `page` | int | ❌ | Página de resultados (default: 1) |
| `per_page` | int | ❌ | Resultados por fuente (1–50, default: 20) |

**Esquema de resultado:**

```json
{
  "query": "montaña niebla",
  "page": 1,
  "count": 87,
  "results": [
    {
      "title": "Montañas en la niebla al amanecer",
      "image": "https://…/thumbnail.jpg",
      "url": "https://unsplash.com/photos/abc",
      "source": "Unsplash",
      "type": "image",
      "download": "https://…/original.jpg",
      "extra": "John Doe - 342 likes",
      "width": 4032,
      "height": 3024
    }
  ]
}
```

### `GET /api/download?url=…`

Proxy de descarga. Resuelve cabeceras `Referer` por sitio, sigue redirecciones y devuelve el archivo con `Content-Disposition: attachment`.

### `GET /api/health`

Estado del servicio y de cada fuente configurada.

---

## 📁 Estructura del proyecto

```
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
```

---

## ⚖️ Licencias del contenido

El software se distribuye bajo licencia MIT. El **contenido mostrado** pertenece a cada fuente y mantiene su licencia original:

| Fuente | Licencia del contenido |
|---|---|
| Openverse, Wikimedia, Met, ArtIC, LOC | Creative Commons / Dominio público |
| Unsplash | [Licencia Unsplash](https://unsplash.com/license) (uso comercial sin atribución) |
| Pixabay | [Content License](https://pixabay.com/service/license-summary/) |
| Coverr | Uso comercial gratuito, atribución recomendada |
| SearXNG (Google/Bing/YouTube) | ⚠️ Respeta los derechos de cada autor — los resultados apuntan a la fuente original |

---

## 🗺️ Roadmap

- [ ] Traducción automática de consultas al inglés para ampliar cobertura
- [ ] Filtro "solo licencia comercial" en la UI
- [ ] Persistencia del cache en Redis
- [ ] Historial de búsquedas y colecciones/favoritos
- [ ] Despliegue en producción (Dockerfile único + Nginx)

---

## 🤝 Contribuciones

Las contribuciones son bienvenidas. Para añadir una nueva fuente multimedia:

1. Crea un parser dedicado (`p_nuevafuente`) que normalice al esquema común de resultados.
2. Añade la llamada en el bloque `tasks` del endpoint `/api/search` (con clave opcional vía `.env`).
3. Incluye la fuente en la tabla de fuentes y en `/api/health`.

## 📄 Licencia

MIT © [diegosancriss16-tech](https://github.com/diegosancriss16-tech)
