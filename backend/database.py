from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "fapec_estudos.db"
ASSETS_IMAGES_DIR = DATA_DIR / "assets" / "images"

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS questoes (
    id TEXT PRIMARY KEY,
    banca TEXT NOT NULL DEFAULT 'FAPEC',
    orgao TEXT NOT NULL,
    ano INTEGER NOT NULL,
    cargo TEXT NOT NULL,
    numero_questao INTEGER NOT NULL,
    area_conhecimento TEXT NOT NULL,
    topicos TEXT NOT NULL DEFAULT '[]',
    texto_apoio TEXT,
    enunciado TEXT NOT NULL,
    imagem_path TEXT,
    alternativas TEXT NOT NULL,
    gabarito TEXT NOT NULL,
    pdf_origem_path TEXT NOT NULL,
    pagina_pdf INTEGER NOT NULL,
    gabarito_pdf_path TEXT,
    pagina_gabarito INTEGER,
    tem_problema BOOLEAN NOT NULL DEFAULT 0,
    descricao_problema TEXT,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tentativas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    questao_id TEXT NOT NULL,
    alternativa_escolhida TEXT NOT NULL,
    acertou BOOLEAN NOT NULL,
    respondida_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (questao_id) REFERENCES questoes(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_questoes_area ON questoes(area_conhecimento);
CREATE INDEX IF NOT EXISTS idx_questoes_problema ON questoes(tem_problema);
CREATE INDEX IF NOT EXISTS idx_tentativas_questao_data ON tentativas(questao_id, respondida_em DESC);
"""


def ensure_directories() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_IMAGES_DIR.mkdir(parents=True, exist_ok=True)


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    ensure_directories()
    with db_session(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        # Safe additive migration for existing SQLite databases
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(questoes)").fetchall()}
        if "gabarito_pdf_path" not in cols:
            conn.execute("ALTER TABLE questoes ADD COLUMN gabarito_pdf_path TEXT;")
        if "pagina_gabarito" not in cols:
            conn.execute("ALTER TABLE questoes ADD COLUMN pagina_gabarito INTEGER;")
