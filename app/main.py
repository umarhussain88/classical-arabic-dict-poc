"""FastAPI server for the Classical Arabic Dictionary POC.

Security-by-omission design (PLAN.md Persona 2):
  - Read-only endpoints only (zero write surface, zero auth/cookies/PII)
  - Strict Content-Security-Policy, X-Content-Type-Options, Referrer-Policy
  - Bounded query lengths (<= 120 chars)
  - Sub-2ms in-RAM search + O(1) root entry lookup
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.search_engine import LexiconSearchEngine

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

engine = LexiconSearchEngine()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        engine.close()


app = FastAPI(
    title="Classical Arabic Dictionary (Lane + Lisān al-ʿArab + Tāj al-ʿArūs)",
    version="0.2.0",
    docs_url="/api/docs",
    redoc_url=None,
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=500)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "interest-cohort=(), camera=(), microphone=(), geolocation=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    if "cache-control" not in response.headers:
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/api/health")
def api_health() -> JSONResponse:
    return JSONResponse(
        {"status": "ok", "roots_loaded": len(engine.docs)},
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/stats")
def api_stats() -> JSONResponse:
    return JSONResponse(
        engine.stats(),
        headers={"Cache-Control": "public, max-age=3600"},
    )


@app.get("/api/search")
def api_search(
    q: str = Query(default="", max_length=120),
    limit: int = Query(default=16, ge=1, le=40),
) -> JSONResponse:
    payload = engine.search(q, limit=limit)
    return JSONResponse(
        payload,
        headers={"Cache-Control": "public, max-age=300"},
    )


@app.get("/api/root/{root_slug}")
def api_root(root_slug: str) -> JSONResponse:
    if len(root_slug) > 32:
        raise HTTPException(status_code=400, detail="Invalid root identifier.")
    entry = engine.get_root_entry(root_slug)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"Root '{root_slug}' not found.")
    return JSONResponse(
        entry,
        headers={"Cache-Control": "public, max-age=86400"},
    )


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def index_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/about")
def about_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/root/{root_slug}")
def root_deep_link(root_slug: str) -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
