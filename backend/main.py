"""
Metabuscador Multimedia Pro - Backend
FastAPI + fuentes libres + cache + manejo de errores por fuente
"""
import os
import time
import asyncio
from typing import Optional
import httpx
import dotenv
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

dotenv.load_dotenv()

UNSPLASH_KEY = os.getenv("UNSPLASH_KEY", "")
PIXABAY_KEY = os.getenv("PIXABAY_KEY", "")

app = FastAPI(title="Metabuscador Multimedia Pro")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------- CACHE ----------------
CACHE: dict = {}
CACHE_TTL = 600  # 10 minutos

def cache_get(key: str):
    item = CACHE.get(key)
    if item and time.time() - item["t"] < CACHE_TTL:
        return item["data"]
    CACHE.pop(key, None)
    return None

def cache_set(key: str, data):
    CACHE[key] = {"t": time.time(), "data": data}

# ---------------- FUENTES ----------------
# Cada fuente devuelve una lista de resultados normalizados:
# {title, image, url, source, type, download, extra}

async def fetch(client, name, url, params, parser, timeout=15):
    """Llama a una fuente de forma segura. Si falla, devuelve [] y no rompe nada."""
    try:
        r = await client.get(url, params=params, timeout=timeout)
        r.raise_for_status()
        return parser(r.json())
    except Exception as e:
        print(f"[{name}] fallo: {e}")
        return []

def p_openverse(d):
    return [{
        "title": r.get("title") or "Sin titulo",
        "image": r.get("thumbnail") or r.get("url"),
        "url": r.get("url"),
        "source": "Openverse",
        "type": "image",
        "download": r.get("url"),
        "extra": r.get("license"),
    } for r in d.get("results", [])]

def p_wikimedia(d):
    out = []
    for p in d.get("query", {}).get("pages", {}).values():
        if "imageinfo" in p:
            info = p["imageinfo"][0]
            out.append({
                "title": p.get("title", "").replace("File:", ""),
                "image": info.get("thumburl") or info.get("url"),
                "url": info.get("descriptionurl"),
                "source": "Wikimedia",
                "type": "image",
                "download": info.get("url"),
                "extra": "CC",
            })
    return out

def p_met(d):
    return [{
        "title": "Met Museum",
        "image": d.get("primaryImageSmall") or d.get("primaryImage"),
        "url": d.get("objectURL"),
        "source": "Met Museum",
        "type": "image",
        "download": d.get("primaryImage"),
        "extra": d.get("department"),
    }] if d.get("primaryImage") else []

def p_met_search(d):
    return d.get("objectIDs", [])[:6]

def p_nasa(d):
    return [{
        "title": item["data"][0].get("title", "NASA"),
        "image": (item.get("links") or [{}])[0].get("href"),
        "url": f"https://images.nasa.gov/details/{item['data'][0].get('nasa_id','')}",
        "source": "NASA",
        "type": item["data"][0].get("media_type", "image"),
        "download": (item.get("links") or [{}])[0].get("href"),
        "extra": item["data"][0].get("description", "")[:120],
    } for item in d.get("collection", {}).get("items", [])[:12]]

def p_inaturalist(d):
    return [{
        "title": f"{r.get('name','Especie')} - {r.get('place_guess','')}"[:100],
        "image": r.get("image_url"),
        "url": r.get("uri") or f"https://www.inaturalist.org/observations/{r.get('id')}",
        "source": "iNaturalist",
        "type": "image",
        "download": r.get("image_url"),
        "extra": f"Observacion {r.get('quality_grade','')}",
    } for r in d.get("results", [])[:12] if r.get("image_url")]

def p_unsplash(d):
    return [{
        "title": r.get("alt_description") or "Unsplash",
        "image": r["urls"].get("small"),
        "url": r.get("links", {}).get("html"),
        "source": "Unsplash",
        "type": "image",
        "download": r["urls"].get("full"),
        "extra": r.get("user", {}).get("name"),
    } for r in d.get("results", [])]

def p_pixabay(d):
    return [{
        "title": r.get("tags", "Pixabay"),
        "image": r.get("webformatURL"),
        "url": r.get("pageURL"),
        "source": "Pixabay",
        "type": "image",
        "download": r.get("largeImageURL"),
        "extra": f"{r.get('likes',0)} likes",
    } for r in d.get("hits", [])]

def p_openverse_audio(d):
    return [{
        "title": r.get("title") or "Audio",
        "image": None,
        "url": r.get("url"),
        "source": "Openverse Audio",
        "type": "audio",
        "download": r.get("url"),
        "extra": r.get("license"),
    } for r in d.get("results", [])]

def p_pexels_videos(d):
    return [{
        "title": v.get("user", {}).get("name", "Pexels"),
        "image": (v.get("image")),
        "url": v.get("url"),
        "source": "Pexels Video",
        "type": "video",
        "download": (v.get("video_files") or [{}])[0].get("link"),
        "extra": f"{v.get('duration',0)}s",
    } for v in d.get("videos", [])]

# ---------------- ENDPOINT PRINCIPAL ----------------
@app.get("/api/search")
async def search(
    q: str = Query(..., min_length=1),
    media_type: Optional[str] = Query(None, description="image | video | audio"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=50),
    source: Optional[str] = Query(None, description="filtrar por nombre de fuente"),
):
    ck = f"{q}|{media_type}|{page}|{per_page}|{source}"
    cached = cache_get(ck)
    if cached is not None:
        return cached

    headers = {"User-Agent": "MetabuscadorPro/1.0 (github.com/diegosancriss16-tech/metabuscador)"}
    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
        tasks = [
            fetch(client, "openverse", "https://api.openverse.org/v1/images/",
                  {"q": q, "page": page, "page_size": per_page}, p_openverse),
            fetch(client, "wikimedia",
                  "https://commons.wikimedia.org/w/api.php",
                  {"action": "query", "format": "json", "generator": "search",
                   "gsrsearch": f"filetype:bitmap {q}", "gsrlimit": 12,
                   "gsrnamespace": 6, "prop": "imageinfo",
                   "iiprop": "url|extmetadata", "iiurlwidth": 400}, p_wikimedia),
            fetch(client, "met", "https://collectionapi.metmuseum.org/public/collection/v1/search",
                  {"q": q, "hasImages": "true"}, p_met_search),
            fetch(client, "nasa", "https://images-api.nasa.gov/search",
                  {"q": q, "media_type": media_type or "image"}, p_nasa),
            fetch(client, "inaturalist", "https://api.inaturalist.org/v1/observations",
                  {"q": q, "photos": "true", "per_page": 12}, p_inaturalist),
        ]

        if UNSPLASH_KEY:
            tasks.append(fetch(client, "unsplash", "https://api.unsplash.com/search/photos",
                               {"query": q, "per_page": per_page, "client_id": UNSPLASH_KEY}, p_unsplash))
        if PIXABAY_KEY:
            tasks.append(fetch(client, "pixabay", "https://pixabay.com/api/",
                               {"key": PIXABAY_KEY, "q": q, "per_page": per_page,
                                "page": page, "safesearch": "true"}, p_pixabay))
            tasks.append(fetch(client, "pexels-videos", "https://pixabay.com/api/videos/",
                               {"key": PIXABAY_KEY, "q": q, "per_page": 8}, p_pexels_videos))

        tasks.append(fetch(client, "openverse-audio", "https://api.openverse.org/v1/audio/",
                            {"q": q, "page_size": 8}, p_openverse_audio))

        # Met: buscar IDs y luego traer objetos (2 pasos)
        met_ids_task = tasks[2]
        results_lists = await asyncio.gather(*tasks)

        results = []
        met_ids = results_lists[2]
        if met_ids:
            met_objects = await asyncio.gather(*[
                fetch(client, "met-obj", f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}",
                      {}, p_met) for oid in met_ids
            ])
            results.extend([r for lst in met_objects for r in lst])

        for i, lst in enumerate(results_lists):
            if i != 2:  # el índice 2 era met_search
                results.extend(lst)

    # deduplicar por url
    seen, unique = set(), []
    for r in results:
        key = r.get("url") or r.get("image")
        if key and key not in seen:
            seen.add(key)
            unique.append(r)

    if media_type:
        unique = [r for r in unique if r.get("type") == media_type]
    if source:
        unique = [r for r in unique if r.get("source", "").lower() == source.lower()]

    data = {"query": q, "page": page, "count": len(unique), "results": unique}
    cache_set(ck, data)
    return data

@app.get("/api/download")
async def download(url: str):
    """Proxy de descarga segura (evita problemas de CORS)."""
    if not url.startswith("http"):
        raise HTTPException(400, "URL invalida")
    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            r = await client.get(url, timeout=30)
            r.raise_for_status()
        except Exception:
            raise HTTPException(502, "No se pudo descargar el archivo")
    media = r.headers.get("content-type", "application/octet-stream")
    return StreamingResponse(
        iter([r.content]),
        media_type=media,
        headers={"Content-Disposition": "attachment"},
    )

@app.get("/api/health")
async def health():
    return {"status": "ok", "cache_size": len(CACHE),
            "unsplash": bool(UNSPLASH_KEY), "pixabay": bool(PIXABAY_KEY)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
