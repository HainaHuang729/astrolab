"""AstroLab FastAPI application entrypoint."""

from __future__ import annotations

import io
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageDraw

from backend.api import (
    documents,
    jobs,
    processes,
    stacking,
    tools,
    v105_routes,
    v10_routes,
    v110_routes,
    v115_routes,
    v95_routes,
)
from backend.engine.plugin_sandbox import discover_and_register_plugins

# Auto-discover & hot-register user sandboxed plugins (`~/.astrolab/plugins/`) at startup
try:
    discover_and_register_plugins(force_reload=False)
except Exception:
    pass

app = FastAPI(title="AstroLab", version="11.5.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(jobs.router)
app.include_router(processes.router)
app.include_router(stacking.router)
app.include_router(tools.router)
app.include_router(v95_routes.router)
app.include_router(v10_routes.router)
app.include_router(v105_routes.router)
app.include_router(v110_routes.router)
app.include_router(v115_routes.router)


@lru_cache(maxsize=1)
def _favicon_bytes() -> bytes:
    im = Image.new("RGBA", (32, 32), (14, 17, 24, 255))
    dr = ImageDraw.Draw(im, "RGBA")
    dr.ellipse((2, 2, 29, 29), fill=(22, 27, 38, 255), outline=(232, 180, 76, 255), width=2)
    dr.ellipse((8, 8, 23, 23), outline=(86, 188, 224, 220), width=1)
    dr.ellipse((13, 13, 18, 18), fill=(248, 212, 130, 255))
    buf = io.BytesIO()
    im.save(buf, format="ICO", sizes=[(32, 32)])
    return buf.getvalue()


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(content=_favicon_bytes(), media_type="image/x-icon")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": "11.5.0"}


FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
