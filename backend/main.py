import asyncio
import os
import httpx
import urllib.parse
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

# Cargar claves desde el archivo .env en la raíz del proyecto
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

app = FastAPI(title="Metabuscador Multimedia Pro")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- CLAVES API (leídas del archivo .env) ---
UNSPLASH_KEY = os.getenv("UNSPLASH_KEY", "")
PIXABAY_KEY = os.getenv("PIXABAY_KEY", "")

# Claves opcionales para repositorios institucionales (regístrate gratis):
# SMITHSONIAN_KEY = "TU_CLAVE_API_DATA_GOV"
# DPLA_KEY = "TU_CLAVE_DPLA"
# EUROPEANA_KEY = "TU_CLAVE_EUROPEANA"

# ==========================================
# 1. BUSCADORES DE IMÁGENES Y VIDEOS
# ==========================================

# 1. iNaturalist
async def buscar_inaturalist(client, query):
    url = "https://api.inaturalist.org/v1/observations"
    params = {"q": query, "per_page": 10, "photos": "true"}
    try:
        r = await client.get(url, params=params, timeout=15.0)
        data = r.json()
        resultados = []
        for obs in data.get("results", []):
            for photo in obs.get("observation_photos", []):
                img_url = photo["photo"]["url"].replace("square", "medium")
                resultados.append({
                    "fuente": "iNaturalist",
                    "tipo": "imagen",
                    "titulo": obs.get("species_guess") or "Observación",
                    "url_media": img_url,
                    "link_original": f"https://www.inaturalist.org/observations/{obs['id']}",
                    "licencia": photo["photo"].get("license_code", ""),
                })
        return resultados
    except:
        return []


# 2. Openverse (Soporta filtro de extensión)
async def buscar_openverse(client, query, formato="todos"):
    url = "https://api.openverse.org/v1/images/"
    headers = {"User-Agent": "MiMetabuscador/1.0"}
    params = {"q": query, "page_size": 15}
    if formato != "todos":
        params["extension"] = formato
    try:
        r = await client.get(url, headers=headers, params=params, timeout=20.0)
        data = r.json()
        return [{
            "fuente": f"Openverse ({item.get('source', 'CC')})",
            "tipo": "imagen",
            "titulo": item.get("title") or "Sin título",
            "url_media": item.get("url"),
            "link_original": item.get("foreign_landing_url"),
            "licencia": item.get("license", ""),
        } for item in data.get("results", [])]
    except:
        return []


# 3. Wikimedia Commons (Soporta filtro mime)
async def buscar_wikimedia(client, query, formato="todos"):
    url = "https://commons.wikimedia.org/w/api.php"
    search_query = f"filetype:bitmap {query}"
    if formato != "todos":
        search_query += f" filemime:image/{formato}"
    params = {
        "action": "query", "format": "json",
        "generator": "search", "gsrsearch": search_query,
        "gsrlimit": 10, "prop": "imageinfo",
        "iiprop": "url|extmetadata", "iiurlwidth": 400
    }
    headers = {"User-Agent": "MiMetabuscador/1.0"}
    try:
        r = await client.get(url, params=params, headers=headers, timeout=15.0)
        data = r.json()
        paginas = data.get("query", {}).get("pages", {})
        resultados = []
        for p in paginas.values():
            info = p.get("imageinfo", [{}])[0]
            resultados.append({
                "fuente": "Wikimedia",
                "tipo": "imagen",
                "titulo": p.get("title", "Archivo"),
                "url_media": info.get("thumburl") or info.get("url"),
                "link_original": info.get("descriptionurl"),
                "licencia": info.get("extmetadata", {}).get("LicenseShortName", {}).get("value", ""),
            })
        return resultados
    except:
        return []


# 4. Library of Congress (EE.UU. - Millones de fotos, mapas, etc.)
async def buscar_loc(client, query, formato="todos"):
    url = "https://www.loc.gov/search/"
    params = {"q": query, "fo": "json", "c": 15}
    if formato != "todos":
        params["fa"] = f"partof:image/{formato}"
    try:
        r = await client.get(url, params=params, timeout=20.0)
        data = r.json()
        resultados = []
        for item in data.get("results", []):
            img_url = None
            if "image_url" in item:
                img_url = item["image_url"][0] if isinstance(item["image_url"], list) else item["image_url"]
            if img_url:
                resultados.append({
                    "fuente": "Library of Congress",
                    "tipo": "imagen",
                    "titulo": item.get("title", "Sin título"),
                    "url_media": img_url,
                    "link_original": item.get("id", ""),
                    "licencia": "Varias (Dominio Público/CC)",
                })
        return resultados
    except:
        return []


# 5. NASA Image and Video Library (EE.UU. - Espacio y ciencia)
async def buscar_nasa(client, query, formato="todos"):
    url = "https://images-api.nasa.gov/search"
    params = {"q": query, "media_type": "image"}
    try:
        r = await client.get(url, params=params, timeout=20.0)
        data = r.json()
        resultados = []
        for item in data.get("collection", {}).get("items", []):
            data_info = item.get("data", [{}])[0]
            links = item.get("links", [{}])
            if links and "href" in links[0]:
                resultados.append({
                    "fuente": "NASA",
                    "tipo": "imagen",
                    "titulo": data_info.get("title", "NASA Image"),
                    "url_media": links[0]["href"],
                    "link_original": f"https://images.nasa.gov/details/{data_info.get('nasa_id', '')}",
                    "licencia": "Dominio Público (NASA)",
                })
        return resultados
    except:
        return []


# 6. The Metropolitan Museum of Art (EE.UU. - Arte)
async def buscar_met(client, query, formato="todos"):
    search_url = "https://collectionapi.metmuseum.org/public/collection/v1/search"
    try:
        r = await client.get(search_url, params={"q": query, "hasImages": "true"}, timeout=15.0)
        data = r.json()
        object_ids = data.get("objectIDs", [])[:10]
        resultados = []
        for obj_id in object_ids:
            try:
                obj_r = await client.get(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{obj_id}", timeout=10.0)
                obj = obj_r.json()
                if obj.get("primaryImageSmall"):
                    resultados.append({
                        "fuente": "The Met",
                        "tipo": "imagen",
                        "titulo": obj.get("title", "Arte"),
                        "url_media": obj["primaryImageSmall"],
                        "link_original": obj.get("objectURL", ""),
                        "licencia": "CC0 / Dominio Público",
                    })
            except:
                continue
        return resultados
    except:
        return []


# 7. Rijksmuseum (Países Bajos - Arte)
async def buscar_rijksmuseum(client, query, formato="todos"):
    url = "https://data.rijksmuseum.nl/search/collection"
    params = {"query": query, "pageSize": 10}
    try:
        r = await client.get(url, params=params, timeout=20.0)
        data = r.json()
        resultados = []
        for item in data.get("items", []):
            img_url = item.get("image", {}).get("url")
            if img_url:
                resultados.append({
                    "fuente": "Rijksmuseum",
                    "tipo": "imagen",
                    "titulo": item.get("title", "Arte"),
                    "url_media": img_url,
                    "link_original": item.get("id", ""),
                    "licencia": "CC0 / Dominio Público",
                })
        return resultados
    except:
        return []


# 8. Internet Archive (Imágenes - Mundial)
async def buscar_archive_img(client, query, formato="todos"):
    url = "https://archive.org/advancedsearch.php"
    params = {"q": f"mediatype:image AND ({query})", "fl[]": ["identifier", "title"], "rows": 10, "output": "json"}
    try:
        r = await client.get(url, params=params, timeout=20.0)
        data = r.json()
        docs = data.get("response", {}).get("docs", [])
        return [{
            "fuente": "Internet Archive",
            "tipo": "imagen",
            "titulo": doc.get("title") or "Imagen de Archivo",
            "url_media": f"https://archive.org/services/img/{doc['identifier']}",
            "link_original": f"https://archive.org/details/{doc['identifier']}",
            "licencia": "Varias",
        } for doc in docs]
    except:
        return []


# 9. Flickr (Feeds públicos - No requiere clave para lo básico)
async def buscar_flickr(client, query, formato="todos"):
    url = "https://api.flickr.com/services/feeds/photos_public.gne"
    params = {"tags": query, "format": "json", "nojsoncallback": 1}
    try:
        r = await client.get(url, params=params, timeout=15.0)
        data = r.json()
        resultados = []
        for item in data.get("items", []):
            resultados.append({
                "fuente": "Flickr (Público)",
                "tipo": "imagen",
                "titulo": item.get("title", "Foto de Flickr"),
                "url_media": item.get("media", {}).get("m"),
                "link_original": item.get("link", ""),
                "licencia": "Varias",
            })
        return resultados
    except:
        return []


# 10. SearXNG (Imágenes y Videos)
async def buscar_searxng(client, query, category="images", formato="todos"):
    url = "http://localhost:8080/search"
    q = f"{query} filetype:{formato}" if formato != "todos" else query
    params = {"q": q, "format": "json", "categories": category}
    try:
        r = await client.get(url, params=params, timeout=20.0)
        data = r.json()
        if category == "images":
            return [{
                "fuente": f"SearXNG ({item.get('engine', 'varios')})",
                "tipo": "imagen",
                "titulo": item.get("title") or "Imagen",
                "url_media": item.get("img_src"),
                "link_original": item.get("url"),
                "licencia": "",
            } for item in data.get("results", []) if item.get("img_src")]
        else:
            return [{
                "fuente": f"SearXNG ({item.get('engine', 'varios')})",
                "tipo": "video",
                "titulo": item.get("title") or "Video",
                "url_media": item.get("thumbnail_src") or item.get("thumbnail") or item.get("img_src"),
                "link_original": item.get("url"),
                "licencia": "",
            } for item in data.get("results", []) if item.get("thumbnail_src") or item.get("thumbnail") or item.get("img_src")]
    except:
        return []


# 11. GBIF (Biodiversidad)
async def buscar_gbif(client, query):
    url = "https://api.gbif.org/v1/occurrence/search"
    params = {"mediaType": "StillImage", "q": query, "limit": 10}
    try:
        r = await client.get(url, params=params, timeout=15.0)
        data = r.json()
        resultados = []
        for obs in data.get("results", []):
            for media in obs.get("media", []):
                if media.get("type") == "StillImage" and media.get("identifier"):
                    resultados.append({
                        "fuente": "GBIF",
                        "tipo": "imagen",
                        "titulo": obs.get("scientificName") or "Registro GBIF",
                        "url_media": media["identifier"],
                        "link_original": f"https://www.gbif.org/occurrence/{obs['key']}",
                        "licencia": media.get("license", ""),
                    })
        return resultados
    except:
        return []


# 12. Phylopic (Siluetas de organismos)
async def buscar_phylopic(client, query):
    url = f"https://api.phylopic.org/images?filter_name={query}"
    try:
        r = await client.get(url, timeout=15.0)
        data = r.json()
        resultados = []
        for img in data.get("_embedded", {}).get("images", []):
            url_imagen = img.get("_links", {}).get("thumbnail", {}).get("href")
            if url_imagen:
                resultados.append({
                    "fuente": "Phylopic",
                    "tipo": "imagen",
                    "titulo": img.get("attribution") or "Silueta",
                    "url_media": url_imagen,
                    "link_original": img.get("_links", {}).get("self", {}).get("href"),
                    "licencia": "CC",
                })
        return resultados
    except:
        return []


# 13. Unsplash
async def buscar_unsplash(client, query, formato="todos"):
    if UNSPLASH_KEY == "":
        return []
    url = "https://api.unsplash.com/search/photos"
    headers = {"Authorization": f"Client-ID {UNSPLASH_KEY}"}
    params = {"query": query, "per_page": 10}
    try:
        r = await client.get(url, headers=headers, params=params, timeout=15.0)
        data = r.json()
        res = [{
            "fuente": "Unsplash",
            "tipo": "imagen",
            "titulo": img.get("description") or img.get("alt_description") or "Foto",
            "url_media": img["urls"]["small"],
            "link_original": img["links"]["html"],
            "licencia": "Unsplash License",
        } for img in data.get("results", [])]
        return res
    except:
        return []


# 14. Pixabay Imágenes
async def buscar_pixabay_img(client, query, formato="todos"):
    if PIXABAY_KEY == "":
        return []
    url = "https://pixabay.com/api/"
    params = {"key": PIXABAY_KEY, "q": query, "per_page": 10, "image_type": "photo"}
    if formato in ["png", "svg"]:
        params["image_type"] = "illustration"
        params["transparency"] = "true"
    try:
        r = await client.get(url, params=params, timeout=15.0)
        data = r.json()
        return [{
            "fuente": "Pixabay",
            "tipo": "imagen",
            "titulo": img.get("tags", "Imagen"),
            "url_media": img.get("webformatURL"),
            "link_original": img.get("pageURL"),
            "licencia": "Pixabay License",
        } for img in data.get("hits", [])]
    except:
        return []


# 15. Pexels Imágenes (Vía SearXNG)
async def buscar_pexels_img(client, query, formato="todos"):
    url = "http://localhost:8080/search"
    q = f"{query} site:pexels.com filetype:{formato}" if formato != "todos" else f"{query} site:pexels.com"
    params = {"q": q, "format": "json", "categories": "images"}
    try:
        r = await client.get(url, params=params, timeout=20.0)
        data = r.json()
        resultados = []
        for item in data.get("results", []):
            if item.get("img_src") and "pexels.com" in item.get("img_src", ""):
                resultados.append({
                    "fuente": "Pexels",
                    "tipo": "imagen",
                    "titulo": item.get("title") or "Imagen de Pexels",
                    "url_media": item.get("img_src"),
                    "link_original": item.get("url"),
                    "licencia": "Pexels License",
                })
        return resultados[:10]
    except:
        return []


# 16. Pixabay Videos
async def buscar_pixabay_video(client, query):
    if PIXABAY_KEY == "":
        return []
    url = "https://pixabay.com/api/videos/"
    params = {"key": PIXABAY_KEY, "q": query, "per_page": 10}
    try:
        r = await client.get(url, params=params, timeout=15.0)
        data = r.json()
        return [{
            "fuente": "Pixabay Video",
            "tipo": "video",
            "titulo": vid.get("tags", "Video"),
            "url_media": vid.get("videos", {}).get("medium", {}).get("url"),
            "link_original": vid.get("pageURL"),
            "licencia": "Pixabay License",
        } for vid in data.get("hits", []) if vid.get("videos", {}).get("medium", {}).get("url")]
    except:
        return []


# 17. Internet Archive Videos
async def buscar_archive_video(client, query):
    url = "https://archive.org/advancedsearch.php"
    params = {"q": f"mediatype:movies AND ({query})", "fl[]": ["identifier", "title"], "rows": 10, "output": "json"}
    try:
        r = await client.get(url, params=params, timeout=20.0)
        data = r.json()
        docs = data.get("response", {}).get("docs", [])
        return [{
            "fuente": "Internet Archive",
            "tipo": "video",
            "titulo": doc.get("title") or "Video de Archivo",
            "url_media": f"https://archive.org/services/img/{doc['identifier']}",
            "link_original": f"https://archive.org/details/{doc['identifier']}",
            "licencia": "Varias",
        } for doc in docs]
    except:
        return []


# 18. Wikimedia Videos
async def buscar_wikimedia_video(client, query):
    url = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action": "query", "format": "json",
        "generator": "search", "gsrsearch": f"filetype:video {query}",
        "gsrlimit": 10, "prop": "imageinfo", "iiprop": "url|extmetadata"
    }
    headers = {"User-Agent": "MiMetabuscador/1.0"}
    try:
        r = await client.get(url, params=params, headers=headers, timeout=15.0)
        data = r.json()
        paginas = data.get("query", {}).get("pages", {})
        resultados = []
        for p in paginas.values():
            info = p.get("imageinfo", [{}])[0]
            if info.get("url"):
                resultados.append({
                    "fuente": "Wikimedia Video",
                    "tipo": "video",
                    "titulo": p.get("title", "Video"),
                    "url_media": info.get("url"),
                    "link_original": info.get("descriptionurl"),
                    "licencia": info.get("extmetadata", {}).get("LicenseShortName", {}).get("value", ""),
                })
        return resultados
    except:
        return []


# ==========================================
# RUTA PRINCIPAL
# ==========================================

@app.get("/buscar")
async def buscar_general(q: str, modo: str = "imagenes", formato: str = "todos"):
    async with httpx.AsyncClient() as client:
        if modo == "videos":
            tareas = [
                buscar_pixabay_video(client, q),
                buscar_archive_video(client, q),
                buscar_wikimedia_video(client, q),
                buscar_searxng(client, q, category="videos"),
            ]
        else:
            tareas = [
                # Fuentes institucionales y gubernamentales
                buscar_loc(client, q, formato=formato),
                buscar_nasa(client, q, formato=formato),
                buscar_met(client, q, formato=formato),
                buscar_rijksmuseum(client, q, formato=formato),
                buscar_archive_img(client, q, formato=formato),
                buscar_flickr(client, q, formato=formato),
                # Fuentes de biodiversidad
                buscar_inaturalist(client, q),
                buscar_gbif(client, q),
                buscar_phylopic(client, q),
                # Bancos de imágenes y superagregadores
                buscar_openverse(client, q, formato=formato),
                buscar_wikimedia(client, q, formato=formato),
                buscar_searxng(client, q, category="images", formato=formato),
                buscar_unsplash(client, q, formato=formato),
                buscar_pixabay_img(client, q, formato=formato),
                buscar_pexels_img(client, q, formato=formato),
            ]

        respuestas = await asyncio.gather(*tareas)

        vistos, resultados = set(), []
        for lista in respuestas:
            for item in lista:
                media_url = item.get("url_media")
                if formato != "todos" and modo == "imagenes":
                    # Filtro de seguridad adicional en el backend
                    if not media_url.lower().split('?')[0].endswith(f".{formato}"):
                        continue
                if media_url and media_url not in vistos:
                    vistos.add(media_url)
                    resultados.append(item)

        return {"total": len(resultados), "resultados": resultados}


# ==========================================
# RUTA DE DESCARGA (Blindada)
# ==========================================

@app.get("/descargar")
async def descargar_archivo(url: str, nombre: str = "archivo"):
    domain = url.split('/')[2] if len(url.split('/')) > 2 else "localhost"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
        "Referer": f"https://{domain}/",
    }
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=30.0, headers=headers) as client:
            r = await client.get(url)
            if r.status_code != 200:
                return Response(content="El servidor de origen bloqueó la descarga.", status_code=400)

            content_type = r.headers.get("content-type", "").lower()
            if "text/html" in content_type or "application/json" in content_type:
                return Response(content="El sitio de origen denegó el acceso.", status_code=403)

            ext = ".mp4" if "video" in content_type else ".jpg"
            if ".png" in content_type or ".png" in url.lower():
                ext = ".png"
            if ".webp" in content_type or ".webp" in url.lower():
                ext = ".webp"
            if ".svg" in content_type or ".svg" in url.lower():
                ext = ".svg"

            nombre_limpio = "".join([c for c in nombre if c.isalpha() or c.isdigit() or c == ' ' or c == '-' or c == '_']).rstrip()
            if not nombre_limpio:
                nombre_limpio = "archivo_metabuscador"
            filename = f"{urllib.parse.quote(nombre_limpio.replace(' ', '_'))}{ext}"

            return Response(
                content=r.content,
                media_type=content_type,
                headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"}
            )
    except Exception as e:
        print(f"Error en descarga: {e}")
        return Response(content="Error de conexión con el servidor original.", status_code=500)
