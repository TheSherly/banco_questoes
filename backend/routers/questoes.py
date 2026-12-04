from __future__ import annotations

import json
import sqlite3
from typing import Literal
from fastapi import APIRouter, HTTPException, Query

from backend.database import db_session
from backend.schemas import (
    AreaCountOut,
    QuestaoOut,
    QuestoesListResponse,
    ReportarProblemaRequest,
    ResponderRequest,
    ResponderResponse,
)

router = APIRouter(prefix="/api", tags=["questoes"])


LATEST_ATTEMPT_CTE = """
WITH ultimas_tentativas AS (
    SELECT
        t.questao_id,
        t.alternativa_escolhida AS ultima_alternativa,
        t.acertou AS ultimo_acertou,
        COUNT(*) OVER (PARTITION BY t.questao_id) AS total_tentativas,
        ROW_NUMBER() OVER (
            PARTITION BY t.questao_id
            ORDER BY t.respondida_em DESC, t.id DESC
        ) AS rn
    FROM tentativas t
),
resumo_questao AS (
    SELECT
        questao_id,
        ultima_alternativa,
        ultimo_acertou,
        total_tentativas
    FROM ultimas_tentativas
    WHERE rn = 1
)
"""


def row_to_questao_out(row: sqlite3.Row) -> QuestaoOut:
    total_tent = int(row["total_tentativas"] or 0)
    if total_tent == 0 or row["ultimo_acertou"] is None:
        ultimo_status: Literal["inedita", "acertou", "errou"] = "inedita"
    elif bool(row["ultimo_acertou"]):
        ultimo_status = "acertou"
    else:
        ultimo_status = "errou"

    raw_img = row["imagem_path"]
    if raw_img:
        raw_img = raw_img.replace("\\", "/").split("/")[-1]

    return QuestaoOut(
        id=row["id"],
        banca=row["banca"],
        orgao=row["orgao"],
        ano=int(row["ano"]),
        cargo=row["cargo"],
        numero_questao=int(row["numero_questao"]),
        area_conhecimento=row["area_conhecimento"],
        topicos=json.loads(row["topicos"] or "[]"),
        texto_apoio=row["texto_apoio"],
        enunciado=row["enunciado"],
        imagem_path=raw_img,
        alternativas=json.loads(row["alternativas"]),
        gabarito=row["gabarito"],
        pdf_origem_path=row["pdf_origem_path"],
        pagina_pdf=int(row["pagina_pdf"]),
        gabarito_pdf_path=row["gabarito_pdf_path"] if "gabarito_pdf_path" in row.keys() else None,
        pagina_gabarito=(
            int(row["pagina_gabarito"])
            if "pagina_gabarito" in row.keys() and row["pagina_gabarito"] is not None
            else None
        ),
        tem_problema=bool(row["tem_problema"]),
        descricao_problema=row["descricao_problema"],
        ultimo_status=ultimo_status,
        ultima_alternativa=row["ultima_alternativa"],
        total_tentativas=total_tent,
    )


def fetch_questao_by_id(conn: sqlite3.Connection, questao_id: str) -> QuestaoOut:
    sql = (
        LATEST_ATTEMPT_CTE
        + """
        SELECT
            q.*,
            rq.ultima_alternativa,
            rq.ultimo_acertou,
            COALESCE(rq.total_tentativas, 0) AS total_tentativas
        FROM questoes q
        LEFT JOIN resumo_questao rq ON rq.questao_id = q.id
        WHERE q.id = ?
        """
    )
    row = conn.execute(sql, (questao_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail=f"Questão '{questao_id}' não encontrada.")
    return row_to_questao_out(row)


@router.get("/areas", response_model=list[AreaCountOut])
def listar_areas() -> list[AreaCountOut]:
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT area_conhecimento, COUNT(*) AS total_questoes
            FROM questoes
            GROUP BY area_conhecimento
            ORDER BY total_questoes DESC, area_conhecimento ASC
            """
        ).fetchall()
        return [
            AreaCountOut(
                area_conhecimento=r["area_conhecimento"],
                total_questoes=int(r["total_questoes"]),
            )
            for r in rows
        ]


@router.get("/questoes", response_model=QuestoesListResponse)
def listar_questoes(
    area: str = Query("aleatoria", description="Área de conhecimento ou 'aleatoria'"),
    status: Literal["todas", "ineditas", "erradas", "acertadas"] = Query("todas"),
    busca: str | None = Query(None, description="Busca livre em enunciado, texto de apoio, tópicos ou cargo"),
    ordem: Literal["sequencial", "aleatoria"] = Query("sequencial"),
    orgao: str | None = Query(None),
    ano: int | None = Query(None),
    limit: int = Query(1000, ge=1, le=10000),
    offset: int = Query(0, ge=0),
) -> QuestoesListResponse:
    where_clauses: list[str] = []
    params: list[object] = []

    if area and area.lower() not in {"aleatoria", "todas", "all"}:
        where_clauses.append("q.area_conhecimento = ?")
        params.append(area)

    if orgao:
        where_clauses.append("q.orgao = ?")
        params.append(orgao)

    if ano is not None:
        where_clauses.append("q.ano = ?")
        params.append(ano)

    if status == "ineditas":
        where_clauses.append("COALESCE(rq.total_tentativas, 0) = 0")
    elif status == "erradas":
        where_clauses.append("rq.ultimo_acertou = 0")
    elif status == "acertadas":
        where_clauses.append("rq.ultimo_acertou = 1")

    if busca and busca.strip():
        term = f"%{busca.strip()}%"
        where_clauses.append(
            "(q.enunciado LIKE ? OR COALESCE(q.texto_apoio, '') LIKE ? OR q.topicos LIKE ? OR q.cargo LIKE ? OR q.orgao LIKE ?)"
        )
        params.extend([term, term, term, term, term])

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
    order_sql = (
        "ORDER BY RANDOM()"
        if ordem == "aleatoria"
        else "ORDER BY q.ano DESC, q.orgao ASC, q.cargo ASC, q.numero_questao ASC"
    )

    with db_session() as conn:
        count_sql = (
            LATEST_ATTEMPT_CTE
            + f"""
            SELECT COUNT(*) AS cnt
            FROM questoes q
            LEFT JOIN resumo_questao rq ON rq.questao_id = q.id
            {where_sql}
            """
        )
        total = int(conn.execute(count_sql, params).fetchone()["cnt"])

        query_sql = (
            LATEST_ATTEMPT_CTE
            + f"""
            SELECT
                q.*,
                rq.ultima_alternativa,
                rq.ultimo_acertou,
                COALESCE(rq.total_tentativas, 0) AS total_tentativas
            FROM questoes q
            LEFT JOIN resumo_questao rq ON rq.questao_id = q.id
            {where_sql}
            {order_sql}
            LIMIT ? OFFSET ?
            """
        )
        rows = conn.execute(query_sql, [*params, limit, offset]).fetchall()
        items = [row_to_questao_out(r) for r in rows]

    return QuestoesListResponse(total=total, items=items)


@router.get("/questoes/{questao_id}", response_model=QuestaoOut)
def obter_questao(questao_id: str) -> QuestaoOut:
    with db_session() as conn:
        return fetch_questao_by_id(conn, questao_id)


@router.post("/questoes/{questao_id}/responder", response_model=ResponderResponse)
def responder_questao(questao_id: str, payload: ResponderRequest) -> ResponderResponse:
    with db_session() as conn:
        q_row = conn.execute(
            "SELECT id, gabarito FROM questoes WHERE id = ?",
            (questao_id,),
        ).fetchone()
        if not q_row:
            raise HTTPException(status_code=404, detail=f"Questão '{questao_id}' não encontrada.")

        gabarito_correto = str(q_row["gabarito"]).upper()
        acertou = payload.alternativa_escolhida == gabarito_correto

        conn.execute(
            """
            INSERT INTO tentativas (questao_id, alternativa_escolhida, acertou)
            VALUES (?, ?, ?)
            """,
            (questao_id, payload.alternativa_escolhida, 1 if acertou else 0),
        )
        total_tent = int(
            conn.execute(
                "SELECT COUNT(*) FROM tentativas WHERE questao_id = ?",
                (questao_id,),
            ).fetchone()[0]
        )

    return ResponderResponse(
        questao_id=questao_id,
        alternativa_escolhida=payload.alternativa_escolhida,
        acertou=acertou,
        gabarito_correto=gabarito_correto,
        total_tentativas=total_tent,
        ultimo_status="acertou" if acertou else "errou",
    )


@router.patch("/questoes/{questao_id}/reportar", response_model=QuestaoOut)
def reportar_problema(questao_id: str, payload: ReportarProblemaRequest) -> QuestaoOut:
    with db_session() as conn:
        cur = conn.execute(
            """
            UPDATE questoes
            SET tem_problema = 1, descricao_problema = ?
            WHERE id = ?
            """,
            (payload.descricao_problema.strip(), questao_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Questão '{questao_id}' não encontrada.")
        return fetch_questao_by_id(conn, questao_id)
