"""
Metabuscador Multimedia Pro v7 — + SearXNG (Google/Bing/YouTube/etc) = 12 fuentes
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
PEXELS_KEY = os.getenv("PEXELS_KEY", "")
COVERR_KEY = os.getenv("COVERR_KEY", "")
SEARXNG_URL = os.getenv("SEARXNG_URL", "").rstrip("/")

app = FastAPI(title="Metabuscador Multimedia Pro v7")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

UA = {"User-Agent": "MetabuscadorPro/7.0 (educational; github.com/diegosancriss16-tech/metabuscador)"}

# ---------------- CACHE ----------------
CACHE: dict = {}
CACHE_TTL = 600

def cache_get(key: str):
    item = CACHE.get(key)
    if item and time.time() - item["t"] < CACHE_TTL:
        return item["data"]
    CACHE.pop(key, None)
    return None

def cache_set(key: str, data):
    CACHE[key] = {"t": time.time(), "data": data}

# ---------------- RELEVANCIA ----------------
def relevance_score(item, terms):
    text = f"{item.get('title','')} {item.get('extra','')}".lower()
    score = sum(1 for t in terms if t in text)
    w, h = item.get("width") or 0, item.get("height") or 0
    if w >= 1200:
        score += 1
    return score

# ---------------- PARSERS ----------------
async def fetch(client, name, url, params, parser, timeout=25, extra_headers=None):
    try:
        r = await client.get(url, params=params, timeout=timeout,
                             headers=extra_headers or {})
        r.raise_for_status()
        return parser(r.json())
    except Exception as e:
        print(f"[{name}] fallo: {e}")
        return []

def p_searxng_images(d):
    out = []
    for r in d.get("results", []):
        img = r.get("img_src")
        if not img:
            continue
        if img.startswith("//"):
            img = "https:" + img
        out.append({
            "title": r.get("title") or "SearXNG",
            "image": img,
            "url": r.get("url"),
            "source": f"SearXNG ({r.get('engine','')})",
            "type": "image",
            "download": img,
            "extra": r.get("engine", ""),
            "width": (r.get("resolution") or [0, 0])[0] if isinstance(r.get("resolution"), list) else 0,
            "height": (r.get("resolution") or [0, 0])[1] if isinstance(r.get("resolution"), list) else 0,
        })
    return out

def p_searxng_videos(d):
    out = []
    for r in d.get("results", []):
        thumb = r.get("thumbnail") or r.get("img_src") or ""
        if thumb.startswith("//"):
            thumb = "https:" + thumb
        out.append({
            "title": r.get("title") or "Video",
            "image": thumb,
            "url": r.get("url"),
            "source": f"SearXNG ({r.get('engine','')})",
            "type": "video",
            "download": r.get("url"),
            "extra": f"{r.get('publishedDate','')} - {r.get('length','')}",
            "width": 0, "height": 0,
        })
    return out

def p_openverse(d):
    return [{
        "title": r.get("title") or "Sin titulo",
        "image": r.get("thumbnail") or r.get("url"),
        "url": r.get("url"),
        "source": "Openverse",
        "type": "image",
        "download": r.get("url"),
        "extra": f"{r.get('license','')} - {r.get('creator','')}",
        "width": r.get("width") or 0,
        "height": r.get("height") or 0,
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
                "extra": "CC - Wikimedia",
                "width": info.get("width") or 0,
                "height": info.get("height") or 0,
            })
    return out

def p_met_search(d):
    return d.get("objectIDs", [])[:8]

def p_met(d):
    return [{
        "title": d.get("title") or "Met Museum",
        "image": d.get("primaryImageSmall") or d.get("primaryImage"),
        "url": d.get("objectURL"),
        "source": "Met Museum",
        "type": "image",
        "download": d.get("primaryImage"),
        "extra": f"{d.get('department','')} - {d.get('artistDisplayName','')}",
        "width": 0, "height": 0,
    }] if d.get("primaryImage") else []

def p_nasa(d):
    return [{
        "title": item["data"][0].get("title", "NASA"),
        "image": (item.get("links") or [{}])[0].get("href"),
        "url": f"https://images.nasa.gov/details/{item['data'][0].get('nasa_id','')}",
        "source": "NASA",
        "type": item["data"][0].get("media_type", "image"),
        "download": (item.get("links") or [{}])[0].get("href"),
        "extra": item["data"][0].get("description", "")[:120],
        "width": 0, "height": 0,
    } for item in d.get("collection", {}).get("items", [])[:12]]

def p_inaturalist(d):
    return [{
        "title": f"{r.get('name','Especie')} - {r.get('place_guess','')}"[:100],
        "image": r.get("image_url"),
        "url": r.get("uri") or f"https://www.inaturalist.org/observations/{r.get('id')}",
        "source": "iNaturalist",
        "type": "image",
        "download": (r.get("image_url") or "").replace("medium", "original"),
        "extra": f"Observacion {r.get('quality_grade','')}",
        "width": 0, "height": 0,
    } for r in d.get("results", [])[:12] if r.get("image_url")]

def p_artic_search(d):
    return d.get("data", [])[:8]

def p_artic(d):
    iiif = d.get("config", {}).get("iiif_url", "https://www.artic.edu/iiif/2")
    img_id = d.get("image_id")
    return [{
        "title": d.get("title") or "Art Institute of Chicago",
        "image": f"{iiif}/{img_id}/full/400,/0/default.jpg" if img_id else None,
        "url": f"https://www.artic.edu/artworks/{d.get('id')}",
        "source": "Art Institute",
        "type": "image",
        "download": f"{iiif}/{img_id}/full/1686,/0/default.jpg" if img_id else None,
        "extra": (d.get("artist_display") or "")[:100],
        "width": (d.get("thumbnail") or {}).get("width") or 0,
        "height": (d.get("thumbnail") or {}).get("height") or 0,
    }] if img_id else []

def p_loc(d):
    out = []
    for r in d.get("results", []):
        urls = r.get("image_url") or []
        img = urls[0] if urls else None
        if not img:
            continue
        out.append({
            "title": (r.get("title") or "Library of Congress")[:100],
            "image": img,
            "url": (r.get("id") or "").split("?")[0],
            "source": "Library of Congress",
            "type": "image",
            "download": img,
            "extra": f"{r.get('date','')} - dominio publico",
            "width": 0, "height": 0,
        })
    return out

def p_unsplash(d):
    return [{
        "title": r.get("alt_description") or r.get("description") or "Unsplash",
        "image": r["urls"].get("small"),
        "url": r.get("links", {}).get("html"),
        "source": "Unsplash",
        "type": "image",
        "download": r["urls"].get("full"),
        "extra": f"{r.get('user', {}).get('name','')} - {r.get('likes',0)} likes",
        "width": r.get("width") or 0,
        "height": r.get("height") or 0,
    } for r in d.get("results", [])]

def p_pixabay(d):
    return [{
        "title": r.get("tags", "Pixabay"),
        "image": r.get("webformatURL"),
        "url": r.get("pageURL"),
        "source": "Pixabay",
        "type": "image",
        "download": r.get("largeImageURL"),
        "extra": f"{r.get('likes', 0)} likes - {r.get('user','')}",
        "width": r.get("imageWidth") or 0,
        "height": r.get("imageHeight") or 0,
    } for r in d.get("hits", [])]

def p_pixabay_video(d):
    return [{
        "title": v.get("user", {}).get("name", "Pixabay"),
        "image": v.get("image"),
        "url": v.get("pageURL"),
        "source": "Pixabay Video",
        "type": "video",
        "download": (v.get("videos", {}).get("hd") or {}).get("link")
                    or (v.get("videos", {}).get("sd") or {}).get("link"),
        "extra": f"{v.get('duration', 0)}s",
        "width": 0, "height": 0,
    } for v in d.get("hits", [])]

def p_coverr(d):
    out = []
    for v in d.get("videos", d.get("hits", [])):
        urls = v.get("urls") or {}
        dl = (urls.get("mp4") or urls.get("hd") or urls.get("sd")
              or v.get("url") or "")
        img = v.get("image") or v.get("thumbnail") or v.get("preview") or ""
        if not dl:
            continue
        out.append({
            "title": v.get("title") or "Coverr",
            "image": img,
            "url": f"https://coverr.co/videos/{v.get('id','')}",
            "source": "Coverr",
            "type": "video",
            "download": dl,
            "extra": f"{v.get('duration', '')} - 4K/HD gratis",
            "width": 0, "height": 0,
        })
    return out

def p_pexels_photos(d):
    return [{
        "title": r.get("alt") or "Pexels",
        "image": r.get("src", {}).get("medium"),
        "url": r.get("url"),
        "source": "Pexels",
        "type": "image",
        "download": r.get("src", {}).get("original"),
        "extra": r.get("photographer"),
        "width": r.get("width") or 0,
        "height": r.get("height") or 0,
    } for r in d.get("photos", [])]

def p_pexels_videos(d):
    return [{
        "title": v.get("user", {}).get("name", "Pexels Video"),
        "image": v.get("image"),
        "url": v.get("url"),
        "source": "Pexels Video",
        "type": "video",
        "download": (v.get("video_files") or [{}])[0].get("link"),
        "extra": f"{v.get('duration', 0)}s",
        "width": 0, "height": 0,
    } for v in d.get("videos", [])]

def p_openverse_audio(d):
    return [{
        "title": r.get("title") or "Audio",
        "image": None,
        "url": r.get("url"),
        "source": "Openverse Audio",
        "type": "audio",
        "download": r.get("url"),
        "extra": r.get("license"),
        "width": 0, "height": 0,
    } for r in d.get("results", [])]

# ---------------- ENDPOINT PRINCIPAL ----------------
@app.get("/api/search")
async def search(
    q: str = Query(..., min_length=1),
    media_type: Optional[str] = Query(None),
    quality: Optional[str] = Query(None, description="normal | high"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=50),
):
    ck = f"{q}|{media_type}|{quality}|{page}|{per_page}"
    cached = cache_get(ck)
    if cached is not None:
        return cached

    q_clean = q.strip()
    terms = [t.lower() for t in q_clean.split() if len(t) > 2]

    async with httpx.AsyncClient(headers=UA, follow_redirects=True) as client:
        # indice 0: openverse | 1: wikimedia | 2: met_search | 3: nasa
        # indice 4: inaturalist | 5: artic_search | 6: loc
        tasks = [
            fetch(client, "openverse", "https://api.openverse.org/v1/images/",
                  {"q": q_clean, "page": page, "page_size": per_page,
                   **({"size": "large"} if quality == "high" else {})}, p_openverse),
            fetch(client, "wikimedia", "https://commons.wikimedia.org/w/api.php",
                  {"action": "query", "format": "json", "generator": "search",
                   "gsrsearch": f"filetype:bitmap {q_clean}", "gsrlimit": 15,
                   "gsrnamespace": 6, "prop": "imageinfo",
                   "iiprop": "url|size", "iiurlwidth": 400}, p_wikimedia),
            fetch(client, "met", "https://collectionapi.metmuseum.org/public/collection/v1/search",
                  {"q": q_clean, "hasImages": "true"}, p_met_search),
            fetch(client, "nasa", "https://images-api.nasa.gov/search",
                  {"q": q_clean, "media_type": media_type or "image"}, p_nasa),
            fetch(client, "inaturalist", "https://api.inaturalist.org/v1/observations",
                  {"q": q_clean, "photos": "true", "per_page": 12}, p_inaturalist),
            fetch(client, "artic", "https://api.artic.edu/api/v1/artworks/search",
                  {"q": q_clean, "limit": 8,
                   "fields": "id,title,image_id,artist_display,thumbnail"}, p_artic_search),
            fetch(client, "loc", "https://www.loc.gov/photos/",
                  {"q": q_clean, "fo": "json", "c": 10}, p_loc,
                  extra_headers={"Accept": "application/json"}),
        ]

        if SEARXNG_URL:
            tasks.append(fetch(client, "searxng-images",
                               f"{SEARXNG_URL}/search",
                               {"q": q_clean, "categories": "images",
                                "format": "json", "safesearch": 1},
                               p_searxng_images))
            if not media_type or media_type == "video":
                tasks.append(fetch(client, "searxng-videos",
                                   f"{SEARXNG_URL}/search",
                                   {"q": q_clean, "categories": "videos",
                                    "format": "json", "safesearch": 1},
                                   p_searxng_videos))

        if UNSPLASH_KEY:
            tasks.append(fetch(client, "unsplash", "https://api.unsplash.com/search/photos",
                               {"query": q_clean, "per_page": per_page,
                                "order_by": "relevant",
                                "content_filter": "high",
                                "client_id": UNSPLASH_KEY}, p_unsplash))

        if PIXABAY_KEY:
            tasks.append(fetch(client, "pixabay", "https://pixabay.com/api/",
                               {"key": PIXABAY_KEY, "q": q_clean, "per_page": per_page,
                                "page": page, "safesearch": "true",
                                "order": "popular", "image_type": "all"}, p_pixabay))
            tasks.append(fetch(client, "pixabay-video", "https://pixabay.com/api/videos/",
                               {"key": PIXABAY_KEY, "q": q_clean, "per_page": 8}, p_pixabay_video))

        if COVERR_KEY:
            tasks.append(fetch(client, "coverr", "https://api.coverr.co/videos",
                               {"query": q_clean, "page_size": 10,
                                "sort": "popular", "urls": "true"},
                               p_coverr,
                               extra_headers={"Authorization": f"Bearer {COVERR_KEY}"}))

        if PEXELS_KEY:
            tasks.append(fetch(client, "pexels", "https://api.pexels.com/v1/search",
                               {"query": q_clean, "per_page": per_page, "page": page},
                               p_pexels_photos,
                               extra_headers={"Authorization": PEXELS_KEY}))
            tasks.append(fetch(client, "pexels-video", "https://api.pexels.com/videos/search",
                               {"query": q_clean, "per_page": 8},
                               p_pexels_videos,
                               extra_headers={"Authorization": PEXELS_KEY}))

        tasks.append(fetch(client, "openverse-audio", "https://api.openverse.org/v1/audio/",
                            {"q": q_clean, "page_size": 8}, p_openverse_audio))

        results_lists = await asyncio.gather(*tasks)

        # Met: 2 pasos
        results = []
        met_ids = results_lists[2]
        if met_ids:
            met_objects = await asyncio.gather(*[
                fetch(client, "met-obj",
                      f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}",
                      {}, p_met) for oid in met_ids
            ])
            results.extend([r for lst in met_objects for r in lst])

        # ArtIC: 2 pasos
        artic_ids = results_lists[5]
        if artic_ids:
            artic_objects = await asyncio.gather(*[
                fetch(client, "artic-obj",
                      f"https://api.artic.edu/api/v1/artworks/{a['id']}",
                      {"fields": "id,title,image_id,artist_display,thumbnail"}, p_artic)
                for a in artic_ids
            ])
            results.extend([r for lst in artic_objects for r in lst])

        for i, lst in enumerate(results_lists):
            if i not in (2, 5):
                results.extend(lst)

    # deduplicar
    seen, unique = set(), []
    for r in results:
        key = r.get("url") or r.get("image")
        if key and key not in seen:
            seen.add(key)
            unique.append(r)

    unique = [r for r in unique if r.get("image") or r.get("type") == "audio"]

    if media_type:
        unique = [r for r in unique if r.get("type") == media_type]

    if terms:
        unique.sort(key=lambda r: relevance_score(r, terms), reverse=True)

    if quality == "high":
        filtered = [r for r in unique if (r.get("width") or 0) >= 1200]
        if filtered:
            unique = sorted(filtered,
                            key=lambda r: (r.get("width") or 0) * (r.get("height") or 0),
                            reverse=True)

    data = {"query": q, "page": page, "count": len(unique), "results": unique}
    cache_set(ck, data)
    return data

@app.get("/api/download")
async def download(url: str):
    if not url.startswith("http"):
        raise HTTPException(400, "URL invalida")
    site = "/".join(url.split("/")[:3])
    headers = {**UA, "Referer": site, "Accept": "*/*"}
    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            r = await client.get(url, headers=headers, timeout=60)
            r.raise_for_status()
        except Exception as e:
            print(f"[download] fallo: {e}")
            raise HTTPException(502, "No se pudo descargar el archivo")
    media = r.headers.get("content-type", "application/octet-stream")
    ext = media.split("/")[-1].split(";")[0][:5] or "jpg"
    return StreamingResponse(
        iter([r.content]),
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="descarga.{ext}"'},
    )

@app.get("/api/health")
async def health():
    searxng_ok = False
    if SEARXNG_URL:
        try:
            async with httpx.AsyncClient(timeout=3) as c:
                r = await c.get(f"{SEARXNG_URL}/healthz")
                searxng_ok = r.status_code == 200
        except Exception:
            searxng_ok = False
    return {"status": "ok", "cache_size": len(CACHE),
            "unsplash": bool(UNSPLASH_KEY),
            "pixabay": bool(PIXABAY_KEY),
            "coverr": bool(COVERR_KEY),
            "searxng": searxng_ok,
            "pexels": bool(PEXELS_KEY)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
