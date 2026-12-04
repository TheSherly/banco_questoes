from __future__ import annotations

from fastapi import APIRouter

from backend.database import db_session
from backend.schemas import DesempenhoArea, DesempenhoDia, DesempenhoResponse

router = APIRouter(prefix="/api", tags=["desempenho"])


@router.get("/desempenho", response_model=DesempenhoResponse)
def obter_desempenho() -> DesempenhoResponse:
    with db_session() as conn:
        total_banco = int(conn.execute("SELECT COUNT(*) FROM questoes").fetchone()[0])
        problemas_pendentes = int(
            conn.execute("SELECT COUNT(*) FROM questoes WHERE tem_problema = 1").fetchone()[0]
        )

        tot_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_respondidas,
                COUNT(DISTINCT questao_id) AS unicas,
                COALESCE(SUM(CASE WHEN acertou = 1 THEN 1 ELSE 0 END), 0) AS acertos,
                COALESCE(SUM(CASE WHEN acertou = 0 THEN 1 ELSE 0 END), 0) AS erros
            FROM tentativas
            """
        ).fetchone()

        total_respondidas = int(tot_row["total_respondidas"] or 0)
        unicas = int(tot_row["unicas"] or 0)
        total_acertos = int(tot_row["acertos"] or 0)
        total_erros = int(tot_row["erros"] or 0)
        taxa_acerto = round((total_acertos / total_respondidas * 100.0), 1) if total_respondidas > 0 else 0.0

        # Fila atual de erradas: questões cuja ÚLTIMA tentativa tem acertou = 0
        fila_erradas = int(
            conn.execute(
                """
                WITH ultimas AS (
                    SELECT
                        questao_id,
                        acertou,
                        ROW_NUMBER() OVER (
                            PARTITION BY questao_id
                            ORDER BY respondida_em DESC, id DESC
                        ) AS rn
                    FROM tentativas
                )
                SELECT COUNT(*) FROM ultimas WHERE rn = 1 AND acertou = 0
                """
            ).fetchone()[0]
        )

        # Evolução temporal por dia
        dia_rows = conn.execute(
            """
            SELECT
                DATE(respondida_em, 'localtime') AS dia,
                COUNT(*) AS total,
                SUM(CASE WHEN acertou = 1 THEN 1 ELSE 0 END) AS acertos,
                SUM(CASE WHEN acertou = 0 THEN 1 ELSE 0 END) AS erros
            FROM tentativas
            GROUP BY DATE(respondida_em, 'localtime')
            ORDER BY dia ASC
            """
        ).fetchall()

        evolucao = [
            DesempenhoDia(
                data=r["dia"],
                acertos=int(r["acertos"] or 0),
                erros=int(r["erros"] or 0),
                total=int(r["total"] or 0),
                taxa_acerto=round((int(r["acertos"] or 0) / int(r["total"]) * 100.0), 1)
                if int(r["total"] or 0) > 0
                else 0.0,
            )
            for r in dia_rows
        ]

        # Desempenho por área de conhecimento
        area_rows = conn.execute(
            """
            SELECT
                q.area_conhecimento,
                COUNT(DISTINCT q.id) AS total_banco,
                COUNT(t.id) AS respondidas,
                COALESCE(SUM(CASE WHEN t.acertou = 1 THEN 1 ELSE 0 END), 0) AS acertos,
                COALESCE(SUM(CASE WHEN t.acertou = 0 THEN 1 ELSE 0 END), 0) AS erros
            FROM questoes q
            LEFT JOIN tentativas t ON t.questao_id = q.id
            GROUP BY q.area_conhecimento
            ORDER BY respondidas DESC, total_banco DESC
            """
        ).fetchall()

        por_area = [
            DesempenhoArea(
                area_conhecimento=r["area_conhecimento"],
                total_banco=int(r["total_banco"]),
                respondidas=int(r["respondidas"] or 0),
                acertos=int(r["acertos"] or 0),
                erros=int(r["erros"] or 0),
                taxa_acerto=round((int(r["acertos"] or 0) / int(r["respondidas"]) * 100.0), 1)
                if int(r["respondidas"] or 0) > 0
                else 0.0,
            )
            for r in area_rows
        ]

    return DesempenhoResponse(
        total_questoes_banco=total_banco,
        questoes_unicas_respondidas=unicas,
        total_respondidas=total_respondidas,
        total_acertos=total_acertos,
        total_erros=total_erros,
        taxa_acerto=taxa_acerto,
        fila_erradas=fila_erradas,
        problemas_pendentes=problemas_pendentes,
        evolucao_temporal=evolucao,
        por_area=por_area,
    )
