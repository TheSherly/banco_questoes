from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.database import ASSETS_IMAGES_DIR, DATA_DIR, PROJECT_ROOT, ensure_directories, init_db
from backend.routers import desempenho, problemas, questoes

FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    ensure_directories()
    init_db()
    yield


app = FastAPI(
    title="FAPEC Questões API",
    version="1.0.0",
    description="API local para estudo de concursos da banca FAPEC",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ensure_directories()
app.mount("/assets", StaticFiles(directory=str(ASSETS_IMAGES_DIR)), name="assets")

app.include_router(questoes.router)
app.include_router(desempenho.router)
app.include_router(problemas.router)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/pdfs/{pdf_path:path}")
def serve_pdf(pdf_path: str) -> FileResponse:
    """Serve original exam PDFs inline so browsers open #page=N directly."""
    clean_rel = pdf_path.lstrip("/")
    for prefix in ("raw_pdfs/", "downloads/", "data/"):
        if clean_rel.startswith(prefix):
            stripped = clean_rel[len(prefix) :]
            if (DATA_DIR / stripped).exists():
                clean_rel = stripped
                break

    resolved = (DATA_DIR / clean_rel).resolve()
    try:
        resolved.relative_to(DATA_DIR.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Acesso negado fora do diretório de dados.") from exc

    if not resolved.is_file() or resolved.suffix.lower() != ".pdf":
        raise HTTPException(status_code=404, detail="Arquivo PDF não encontrado.")

    return FileResponse(
        path=str(resolved),
        media_type="application/pdf",
        content_disposition_type="inline",
    )


if (FRONTEND_DIST_DIR / "static").is_dir():
    app.mount(
        "/static",
        StaticFiles(directory=str(FRONTEND_DIST_DIR / "static")),
        name="frontend-static",
    )


@app.get("/", include_in_schema=False)
def serve_spa_index() -> FileResponse:
    index_file = FRONTEND_DIST_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(
            status_code=404,
            detail="Frontend ainda não compilado. Execute 'npm run dev' ou 'npm run build' em frontend/.",
        )
    return FileResponse(str(index_file))

